"""Offline integration with a real rclone crypt remote on a temporary disk."""
import contextlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile

SCRIPT = Path(__file__).resolve().parent / "offsite-backup.py"
if not SCRIPT.exists():
    SCRIPT = Path(__file__).resolve().parents[1] / "ops" / "offsite-backup.py"

def run(*args, **kw):
    return subprocess.run(args, check=True, text=True, capture_output=True, **kw)

with tempfile.TemporaryDirectory(prefix="pfs-offsite-test-") as directory:
    root = Path(directory)
    config = root / "rclone.conf"
    env = dict(os.environ, RCLONE_CONFIG=str(config))
    encrypted = root / "encrypted"
    encrypted.mkdir()
    password = run("rclone", "obscure", "temporary-unit-test-password").stdout.strip()
    config.write_text(f"[encrypted]\ntype = crypt\nremote = {encrypted}\npassword = {password}\nfilename_encryption = standard\ndirectory_name_encryption = true\n\n[plain]\ntype = local\n")
    data = root / "data"; games = data / "football-v2.db.games"; games.mkdir(parents=True)
    archive = "a" * 32; blank = "b" * 32
    manifest = {"Version":1,"ActiveId":"original","Games":[{"Id":id,"Name":name,"Archived":archived,"CreatedUtc":"2027-01-01T00:00:00Z"} for id,name,archived in (("original","Principal",False),(archive,"Archivada",True),(blank,"Nueva",False))]}
    (games / "games.json").write_text(json.dumps(manifest))
    (games / archive).mkdir(); (games / blank).mkdir()
    (games / blank / "football.db").touch()
    def make_db(path, value):
        con = sqlite3.connect(path)
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript("CREATE TABLE Courses(value TEXT); CREATE TABLE SimulationJobs(value TEXT); CREATE TABLE Teams(value TEXT); CREATE TABLE Fixtures(value TEXT);")
        con.execute("INSERT INTO Courses VALUES (?)",(value,))
        con.commit()
        return con
    # Keep WAL writer open; a naive copy of the database file would miss rows.
    with contextlib.closing(make_db(data / "football-v2.db","en WAL")) as original, contextlib.closing(make_db(games / archive / "football.db","historial")) as archived:
        try:
            args = [sys.executable,str(SCRIPT),"snapshot","--data-dir",str(data),"--work-dir",str(root/"work"),"--remote"]
            invalid = subprocess.run(args+["plain:"],env=env,capture_output=True,text=True)
            assert invalid.returncode != 0
            result = run(*args,"encrypted:",env=env)
            print(result.stdout)
            stamp = re.search(r"COPIA COMPLETA VERIFICADA: (\S+)",result.stdout).group(1)
            # The physical remote contains no plaintext marker or DB names.
            assert list(encrypted.rglob("*"))
            assert not list(encrypted.rglob("complete.json"))
            assert not list(encrypted.rglob("*.gz"))
            output = root / "restored"
            restore = [sys.executable,str(SCRIPT),"restore","--remote","encrypted:","--snapshot",stamp,"--output"]
            print(run(*restore,str(output),env=env).stdout)
            assert json.loads((output/"football-v2.db.games/games.json").read_text())==manifest
            for path,value in [(output/"football-v2.db","en WAL"),(output/"football-v2.db.games"/archive/"football.db","historial")]:
                with sqlite3.connect(path) as con:
                    assert con.execute("SELECT value FROM Courses").fetchone()[0]==value
            assert (output/"football-v2.db.games"/blank/"football.db").stat().st_size==0
            assert subprocess.run(restore+[str(output)],env=env,capture_output=True).returncode != 0
            # Simulate corruption through encrypted backend (valid encryption, wrong file).
            corrupt = root/"bad"; corrupt.write_bytes(b"not a database")
            run("rclone","copyto",str(corrupt),f"encrypted:snapshots/{stamp}/original.db.gz", "--ignore-times", env=env)
            failed = root/"failed"
            assert subprocess.run(restore+[str(failed)],env=env,capture_output=True).returncode != 0
            assert not failed.exists()
            # Without the last-written marker, restoration is forbidden.
            missing = root/"missing"
            run("rclone","deletefile",f"encrypted:snapshots/{stamp}/complete.json",env=env)
            assert subprocess.run(restore+[str(missing)],env=env,capture_output=True).returncode != 0
            assert not missing.exists()
        finally:
            pass
print("OK: WAL, archivo, partida vacía, cifrado, restauración, corrupción, conjunto incompleto y no sobrescritura.")
