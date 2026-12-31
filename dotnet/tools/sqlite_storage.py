"""Read-only storage diagnosis or independent losslessly compressed SQLite copy."""
import argparse
import base64
from contextlib import closing
import gzip
import json
import os
from pathlib import Path
import sqlite3
import tempfile

PREFIX = "pfs:gzip:v1:"
BATCH = 256


def decode(value):
    if value is not None and value.startswith(PREFIX):
        return gzip.decompress(base64.b64decode(value[len(PREFIX):], validate=True)).decode("utf-8")
    return value


def encode(value):
    if value is None or value.startswith(PREFIX):
        return value
    raw = value.encode("utf-8")
    if len(raw) < 256:
        return value
    packed = PREFIX + base64.b64encode(gzip.compress(raw, compresslevel=1, mtime=0)).decode("ascii")
    return packed if len(packed) < len(raw) else value


def readonly(path):
    return sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)


def verify_schema(con):
    required = {"Courses": {"Id", "Region", "Year"}, "Fixtures": {"CourseId", "Sequence", "ReportJson"}}
    for table, columns in required.items():
        actual = {r[1] for r in con.execute(f'PRAGMA table_info("{table}")')}
        if not columns <= actual:
            raise ValueError("No se reconoce una base SQLite de Pokémon Football Sim (.NET).")


def diagnosis(con):
    verify_schema(con)
    page_size = con.execute("PRAGMA page_size").fetchone()[0]
    pages = con.execute("PRAGMA page_count").fetchone()[0]
    free = con.execute("PRAGMA freelist_count").fetchone()[0]
    result = {"database_bytes": page_size * pages, "free_page_bytes": page_size * free, "tables": {}}
    for name, in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"):
        escaped = name.replace('"', '""')
        result["tables"][name] = con.execute(f'SELECT count(*) FROM "{escaped}"').fetchone()[0]
    result["match_reports"] = dict(zip(("count", "encoded_count", "stored_bytes"), con.execute(
        "SELECT count(*),coalesce(sum(substr(ReportJson,1,?)=?),0),coalesce(sum(length(CAST(ReportJson AS BLOB))),0) FROM Fixtures WHERE ReportJson IS NOT NULL",
        (len(PREFIX), PREFIX)).fetchone()))
    # Payload-level attribution also works on SQLite builds without dbstat.
    result["json_payloads"] = {}
    for table, column in (("Courses", "ManagementJson"), ("FifpEditions", "Payload"),
                          ("SimulationJobs", "Report"), ("SimulationJobs", "PerformanceJson"),
                          ("WorldWindows", "Detail")):
        if column not in {r[1] for r in con.execute(f'PRAGMA table_info("{table}")')}:
            continue
        count, size, encoded = con.execute(
            f'SELECT count("{column}"),coalesce(sum(length(CAST("{column}" AS BLOB))),0),'
            f'coalesce(sum(substr("{column}",1,?)=?),0) FROM "{table}"',
            (len(PREFIX), PREFIX)).fetchone()
        result["json_payloads"][f"{table}.{column}"] = {"count": count, "stored_bytes": size, "encoded_count": encoded}
    try:
        result["objects_by_bytes"] = dict(con.execute("SELECT name,sum(pgsize) FROM dbstat GROUP BY name ORDER BY sum(pgsize) DESC"))
    except sqlite3.OperationalError:
        result["objects_by_bytes"] = None  # some SQLite builds lack dbstat
    return result


def analyze(source):
    with closing(readonly(source)) as con:
        con.execute("BEGIN")
        return diagnosis(con)


def compact_copy(source, destination, progress=None, extended=False):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    if destination.exists() or destination == source:
        raise FileExistsError("El destino ya existe; no se sobrescribe.")
    if not destination.parent.is_dir():
        raise FileNotFoundError(destination.parent)
    fd, temp = tempfile.mkstemp(prefix=".pfs-compact-", suffix=".db", dir=destination.parent)
    os.close(fd)
    tmp = Path(temp)
    try:
        with closing(readonly(source)) as original, closing(sqlite3.connect(tmp)) as copy:
            original.execute("BEGIN")
            before = diagnosis(original)
            original.backup(copy)
            copy.execute("PRAGMA journal_mode=DELETE")
            compressed, processed, last = 0, 0, None
            while True:
                sql = "SELECT rowid,ReportJson FROM Fixtures WHERE ReportJson IS NOT NULL"
                args = ()
                if last is not None:
                    sql += " AND rowid>?"
                    args = (last,)
                rows = copy.execute(sql + " ORDER BY rowid LIMIT ?", (*args, BATCH)).fetchall()
                if not rows:
                    break
                changes = []
                for key, value in rows:
                    raw = decode(value)  # also validates every pre-existing envelope
                    packed = encode(value)
                    if packed != value:
                        if decode(packed) != raw:
                            raise ValueError(f"Error de ida y vuelta en acta {key}.")
                        changes.append((packed, key))
                copy.executemany("UPDATE Fixtures SET ReportJson=? WHERE rowid=?", changes)
                copy.commit()
                processed += len(rows)
                compressed += len(changes)
                last = rows[-1][0]
                if progress and (processed % (BATCH * 40) == 0):
                    progress(processed)
            extra = {}
            if extended:
                # A management snapshot can be several MiB; keep the batch small.
                for table, column in (("Courses", "ManagementJson"), ("FifpEditions", "Payload")):
                    if column not in {r[1] for r in copy.execute(f'PRAGMA table_info("{table}")')}:
                        continue
                    changed, total, last_row = 0, 0, None
                    while True:
                        where = f'"{column}" IS NOT NULL'
                        args = ()
                        if last_row is not None:
                            where += " AND rowid>?"
                            args = (last_row,)
                        batch = copy.execute(f'SELECT rowid,"{column}" FROM "{table}" WHERE {where} ORDER BY rowid LIMIT 4', args).fetchall()
                        if not batch:
                            break
                        for key, value in batch:
                            raw = decode(value)
                            packed = encode(value)
                            if decode(packed) != raw:
                                raise ValueError(f"Error de ida y vuelta en {table}.{column}, fila {key}.")
                            if packed != value:
                                copy.execute(f'UPDATE "{table}" SET "{column}"=? WHERE rowid=?', (packed, key))
                                changed += 1
                        total += len(batch)
                        last_row = batch[-1][0]
                        copy.commit()
                    extra[f"{table}.{column}"] = {"verified": total, "newly_compressed": changed}
            copy.execute("VACUUM")
            if copy.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise ValueError("La copia no superó quick_check.")
            after = diagnosis(copy)
            if before["tables"] != after["tables"] or processed != before["match_reports"]["count"] or processed != after["match_reports"]["count"]:
                raise ValueError("Los recuentos no coinciden.")
            for key, detail in extra.items():
                if before["json_payloads"][key]["count"] != detail["verified"] or after["json_payloads"][key]["count"] != detail["verified"]:
                    raise ValueError("Los recuentos de gestión/FIFP no coinciden.")
        # Atomic no-overwrite publication on filesystems that support hardlinks.
        # If unsupported, fail safely and never replace a prior destination.
        os.link(tmp, destination)
        return {"source": str(source), "destination": str(destination), "newly_compressed": compressed,
                "extended": extra, "before": before, "after": after, "saved_bytes": before["database_bytes"] - after["database_bytes"]}
    finally:
        for path in (tmp, Path(temp+"-journal"), Path(temp+"-wal"), Path(temp+"-shm")):
            path.unlink(missing_ok=True)


def main():
    import sys
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--copy", type=Path, help="Crea una copia comprimida nueva; cerrar PFS antes.")
    parser.add_argument("--extended", action="store_true", help="Comprime gestión y FIFP además de actas; copia requiere alpha 11.2 o posterior.")
    args = parser.parse_args()
    if args.extended and not args.copy:
        parser.error("--extended requiere --copy")
    try:
        result = compact_copy(args.source, args.copy, lambda n: print(f"Actas verificadas: {n}", file=sys.stderr), extended=args.extended) if args.copy else analyze(args.source)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.exit(1, f"Operación cancelada: {exc}\n")


if __name__ == "__main__":
    main()
