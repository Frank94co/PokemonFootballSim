#!/usr/bin/env python3
"""Host-only encrypted offsite snapshots of PFS game data (Linux, Python 3.10+)."""
import argparse
import contextlib
import datetime as dt
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import tempfile
import time
import uuid

ORIGINAL = "football-v2.db"
GAME_DIR = ORIGINAL + ".games"
ID = re.compile(r"original|[0-9a-f]{32}")
STAMP = re.compile(r"\d{8}T\d{6}Z-[0-9a-f]{12}")
HASH = re.compile(r"[0-9a-f]{64}")
CHUNK = 1024 * 1024


def fail(message):
    raise RuntimeError(message)


def run(*args, capture=False):
    return subprocess.run(args, check=True, text=True, capture_output=capture).stdout


def remote_name(value):
    # Only a configured encrypted remote, not a local path or an inline backend.
    if not re.fullmatch(r"[A-Za-z0-9_-]+:", value):
        fail("Indica un remoto crypt dedicado, por ejemplo pfscrypt:")
    entries = run("rclone", "listremotes", "--long", capture=True).splitlines()
    if not any(line.split() == [value, "crypt"] for line in entries):
        fail("El remoto debe existir y ser de tipo crypt.")
    return value


def rclone(*args):
    return ["rclone", *args, "--contimeout", "30s", "--timeout", "5m", "--retries", "3"]


def digest_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else digest_stream(stream)


def digest_stream(stream):
    h = hashlib.sha256()
    for chunk in iter(lambda: stream.read(CHUNK), b""):
        h.update(chunk)
    return h.hexdigest()


def remote_digest(path):
    with subprocess.Popen(rclone("cat", path), stdout=subprocess.PIPE) as proc:
        result = digest_stream(proc.stdout)
        if proc.wait() != 0:
            fail("No se pudo leer el objeto remoto: " + path)
    return result


def upload(path, target):
    want = digest_file(path)
    subprocess.run(rclone("copyto", str(path), target, "--immutable"), check=True)
    if remote_digest(target) != want:
        fail("La copia remota no coincide: " + target)
    return want


def regular(path):
    if not path.is_file() or path.is_symlink():
        fail("Archivo ausente o no regular: " + str(path))
    return path


def read_manifest(data):
    path = data / GAME_DIR / "games.json"
    if not path.exists():
        fail("No se encuentra games.json; comprueba el volumen y que el gestor esté habilitado.")
    if path.parent.is_symlink():
        fail("Directorio de partidas no regular.")
    raw = regular(path).read_bytes()
    manifest = json.loads(raw)
    validate_manifest(manifest)
    return raw, manifest


def validate_manifest(manifest):
    if not isinstance(manifest, dict) or manifest.get("Version") != 1 or not isinstance(manifest.get("Games"), list):
        fail("Registro de partidas incompatible.")
    slots = manifest["Games"]
    ids = []
    for slot in slots:
        if not isinstance(slot, dict) or not isinstance(slot.get("Id"), str) or not ID.fullmatch(slot["Id"]):
            fail("Identificador de partida inválido.")
        if not isinstance(slot.get("Name"), str) or not slot["Name"].strip() or not isinstance(slot.get("Archived"), bool):
            fail("Datos de partida inválidos.")
        ids.append(slot["Id"])
    if len(ids) != len(set(ids)) or "original" not in ids or not any(
        x["Id"] == manifest.get("ActiveId") and not x["Archived"] for x in slots
    ):
        fail("El registro no contiene una selección válida.")
    return ids


def db_path(data, game):
    if game == "original":
        return data / ORIGINAL
    directory = data / GAME_DIR / game
    if directory.is_symlink():
        fail("Directorio de partida no regular.")
    return directory / "football.db"


def verify_db(path):
    with contextlib.closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as con:
        if con.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            fail("SQLite no superó quick_check: " + str(path))
        names = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"Courses", "SimulationJobs", "Teams", "Fixtures"}.issubset(names):
            fail("No es una base PFS reconocible: " + str(path))


def online_backup(source, destination):
    regular(source)
    deadline = time.monotonic() + 3600
    def progress(status, remaining, total):
        if time.monotonic() > deadline:
            fail("La copia SQLite excedió una hora; vuelve a probar sin simulaciones.")
    with contextlib.closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=5)) as origin:
        with contextlib.closing(sqlite3.connect(destination)) as target:
            origin.backup(target, pages=1024, progress=progress, sleep=.1)
    verify_db(destination)


def volume_path(volume):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", volume):
        fail("Nombre de volumen inválido.")
    return Path(run("docker", "volume", "inspect", "--format", "{{.Mountpoint}}", volume, capture=True).strip()).resolve(strict=True)


def snapshot(args, remote):
    data = volume_path(args.volume) if args.volume else Path(args.data_dir).resolve(strict=True)
    work = Path(args.work_dir).resolve()
    if work == data or data in work.parents:
        fail("La carpeta temporal debe estar fuera del volumen de producción.")
    work.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (work / ".snapshot.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        raw, manifest = read_manifest(data)
        snapshot_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:12]
        dest = remote + "snapshots/" + snapshot_id + "/"
        print("Conjunto:", snapshot_id, flush=True)
        files = []
        with tempfile.TemporaryDirectory(prefix="pfs-", dir=work) as directory:
            temp = Path(directory)
            for game in validate_manifest(manifest):
                source = regular(db_path(data, game))
                if shutil.disk_usage(work).free < 2 * source.stat().st_size + 256 * 1024**2:
                    fail("Espacio temporal insuficiente (dos veces el tamaño de la partida + margen).")
                print("Copiando SQLite:", game, flush=True)
                db = temp / "snapshot.db"
                packed = temp / (game + ".db.gz")
                empty = source.stat().st_size == 0 and game != manifest["ActiveId"]
                if empty:
                    # Never-opened slots are deliberately zero-byte placeholders.
                    db.touch()
                    if source.stat().st_size != 0:
                        fail("La partida vacía cambió durante la copia.")
                else:
                    online_backup(source, db)
                with db.open("rb") as inp, gzip.open(packed, "wb", compresslevel=1) as out:
                    shutil.copyfileobj(inp, out, CHUNK)
                db.unlink()
                compressed_size = packed.stat().st_size
                checksum = upload(packed, dest + packed.name)
                files.append({"id": game, "name": packed.name, "sha256": checksum, "bytes": compressed_size, "empty": empty})
                packed.unlink()
                print("Verificado en nube:", game, compressed_size, "bytes", flush=True)
            if read_manifest(data)[0] != raw:
                fail("El registro cambió durante la copia; no se publicará el marcador. Repite sin cambiar partidas.")
            complete = temp / "complete.json"
            complete.write_text(json.dumps({"format": 1, "snapshot": snapshot_id,
                "games": manifest, "files": files}, ensure_ascii=False, indent=2), encoding="utf-8")
            upload(complete, dest + "complete.json")
        print("COPIA COMPLETA VERIFICADA:", snapshot_id, flush=True)


def restore(args, remote):
    if not STAMP.fullmatch(args.snapshot):
        fail("Identificador de conjunto inválido.")
    output = Path(args.output).absolute()
    if output.exists() or output.is_symlink():
        fail("La carpeta de restauración ya existe.")
    if not output.parent.is_dir():
        fail("El directorio padre debe existir.")
    source = remote + "snapshots/" + args.snapshot + "/"
    # Marker exists only after all databases have been individually verified.
    with tempfile.TemporaryDirectory(prefix="pfs-restore-", dir=output.parent) as directory:
        temp = Path(directory)
        marker = temp / "complete.json"
        subprocess.run(rclone("copyto", source + "complete.json", str(marker)), check=True)
        bundle = json.loads(marker.read_text(encoding="utf-8"))
        if bundle.get("format") != 1 or bundle.get("snapshot") != args.snapshot:
            fail("Marcador de conjunto incompatible.")
        manifest = bundle["games"]
        ids = validate_manifest(manifest)
        records = bundle["files"]
        if not isinstance(records, list) or [x["id"] for x in records] != ids:
            fail("El marcador no corresponde a las partidas.")
        data = temp / "data"
        (data / GAME_DIR).mkdir(parents=True)
        for record in records:
            game = record["id"]
            name = game + ".db.gz"
            if record["name"] != name or not isinstance(record["sha256"], str) or not HASH.fullmatch(record["sha256"]):
                fail("Metadatos inválidos.")
            packed = temp / name
            subprocess.run(rclone("copyto", source + name, str(packed)), check=True)
            if packed.stat().st_size != record["bytes"] or digest_file(packed) != record["sha256"]:
                fail("El archivo descargado no supera SHA-256.")
            db = db_path(data, game)
            db.parent.mkdir(parents=True, exist_ok=True)
            with gzip.open(packed, "rb") as inp, db.open("xb") as out:
                shutil.copyfileobj(inp, out, CHUNK)
            if record.get("empty") is True:
                if game == manifest["ActiveId"] or db.stat().st_size != 0:
                    fail("Marcador de partida vacía inválido.")
            else:
                verify_db(db)
            packed.unlink()
            print("Restaurada y verificada:", game, flush=True)
        (data / GAME_DIR / "games.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
        # No production file is overwritten, no active game is changed.
        if output.exists() or output.is_symlink():
            fail("La carpeta de restauración ya existe.")
        data.rename(output)
    print("RESTAURACIÓN VERIFICADA:", output, flush=True)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    save = sub.add_parser("snapshot")
    source = save.add_mutually_exclusive_group(required=True)
    source.add_argument("--volume")
    source.add_argument("--data-dir", help="Solo para pruebas o una copia aislada")
    save.add_argument("--work-dir", default="/var/lib/pfs-offsite")
    recover = sub.add_parser("restore")
    recover.add_argument("--snapshot", required=True)
    recover.add_argument("--output", required=True)
    for command in (save, recover):
        command.add_argument("--remote", required=True, help="Remoto rclone crypt dedicado, con dos puntos")
    args = parser.parse_args()
    try:
        remote = remote_name(args.remote)
        (snapshot if args.command == "snapshot" else restore)(args, remote)
    except (RuntimeError, OSError, ValueError, KeyError, sqlite3.Error, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"ERROR: {exc}\n")


if __name__ == "__main__":
    main()
