"""Isolated tests for the offline storage tool. Python standard library only."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from sqlite_storage import PREFIX, analyze, compact_copy, decode, encode

with tempfile.TemporaryDirectory(prefix="pfs-storage-") as directory:
    source = Path(directory) / "original.db"
    dest = Path(directory) / "copy.db"
    other = Path(directory) / "second.db"
    report = json.dumps({"Home":{"Starting":[{"Id":f"club:{n}","Name":"Héctor 松本","Number":n,"Position":1,"Overall":60.1} for n in range(1,12)]},
                         "Away":{"Starting":[{"Id":f"rival:{n}","Name":"Álvaro García","Number":n,"Position":2,"Overall":67.5} for n in range(1,12)]},
                         "Events":[{"Minute":44,"Kind":"goal","PlayerName":"Héctor 松本"}]}, ensure_ascii=False)
    assert decode(encode(report)) == report
    assert encode(report).startswith(PREFIX)
    assert encode("{}") == "{}"
    with closing(sqlite3.connect(source)) as con:
        con.executescript("CREATE TABLE Courses(Id TEXT PRIMARY KEY,Region TEXT,Year INTEGER,ManagementJson TEXT);"
                          "CREATE TABLE Fixtures(CourseId TEXT,Sequence INTEGER,ReportJson TEXT,HomeGoals INTEGER,AwayGoals INTEGER,PRIMARY KEY(CourseId,Sequence));"
                          "CREATE TABLE Players(Id TEXT,Name TEXT);"
                          "INSERT INTO Courses VALUES('A','JHT',2020,'{}');"
                          "INSERT INTO Players VALUES('P1','Héctor');")
        rows = [("A", n, report + " " * (n % 10), 1, 0) for n in range(1,1200)]
        rows += [("A",1200,None,None,None),("A",1201,encode(report),2,1),("A",1202,"{}",0,0)]
        con.executemany("INSERT INTO Fixtures VALUES(?,?,?,?,?)", rows)
        con.commit()
    before_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    before = analyze(source)
    assert before["json_payloads"]["Courses.ManagementJson"] == {"count": 1, "stored_bytes": 2, "encoded_count": 0}
    result = compact_copy(source, dest)
    assert result["newly_compressed"] == 1199
    assert result["before"] == before
    assert result["saved_bytes"] > 0
    assert hashlib.sha256(source.read_bytes()).hexdigest() == before_hash
    with closing(sqlite3.connect(dest)) as con:
        stored = con.execute("SELECT * FROM Fixtures ORDER BY Sequence").fetchall()
        assert [(a,b,decode(c),d,e) for a,b,c,d,e in stored] == [(a,b,decode(c),d,e) for a,b,c,d,e in rows]
        assert con.execute("SELECT * FROM Players").fetchall() == [("P1","Héctor")]
        assert con.execute("PRAGMA quick_check").fetchall() == [("ok",)]
    assert compact_copy(dest,other)["newly_compressed"] == 0
    ext_source=Path(directory)/"extended-source.db"
    ext_dest=Path(directory)/"extended.db"
    with closing(sqlite3.connect(source)) as old, closing(sqlite3.connect(ext_source)) as new:
        old.backup(new)
        new.execute("UPDATE Courses SET ManagementJson=?", (report,))
        new.execute("CREATE TABLE FifpEditions(Id TEXT PRIMARY KEY,Payload TEXT)")
        new.execute("INSERT INTO FifpEditions VALUES('F1',?)",(report,))
        new.commit()
    ext_hash=hashlib.sha256(ext_source.read_bytes()).hexdigest()
    ext=compact_copy(ext_source,ext_dest,extended=True)
    assert ext["extended"]["Courses.ManagementJson"]=={"verified":1,"newly_compressed":1}
    assert ext["extended"]["FifpEditions.Payload"]=={"verified":1,"newly_compressed":1}
    assert hashlib.sha256(ext_source.read_bytes()).hexdigest()==ext_hash
    with closing(sqlite3.connect(ext_dest)) as con:
        assert decode(con.execute("SELECT ManagementJson FROM Courses").fetchone()[0])==report
        assert decode(con.execute("SELECT Payload FROM FifpEditions").fetchone()[0])==report
        con.execute("UPDATE FifpEditions SET Payload=?", (PREFIX+"bad",))
        con.commit()
    try:
        compact_copy(ext_dest,Path(directory)/"bad-extended.db",extended=True)
        raise AssertionError("Aceptó FIFP comprimido corrupto.")
    except ValueError:
        assert not (Path(directory)/"bad-extended.db").exists()

    try:
        compact_copy(source,dest)
        raise AssertionError("Sobrescribió un destino existente.")
    except FileExistsError:
        pass
    bad = Path(directory)/"corrupt.db"
    with closing(sqlite3.connect(other)) as con:
        con.execute("UPDATE Fixtures SET ReportJson=? WHERE Sequence=1",(PREFIX+"not-valid",))
        con.commit()
    try:
        compact_copy(other,bad)
        raise AssertionError("Aceptó un acta comprimida corrupta.")
    except ValueError:
        assert not bad.exists()
    print(f"OK: copia, Unicode, recuentos, no sobrescritura, corrupción y origen intacto. "
          f"Muestra sintética: {before['database_bytes']:,} -> {result['after']['database_bytes']:,} bytes.")
