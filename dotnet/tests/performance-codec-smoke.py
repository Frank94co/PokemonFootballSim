"""Cross-language benchmark test. Requires built .NET Worker."""
import hashlib
import json
from contextlib import closing
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from sqlite_storage import encode

with tempfile.TemporaryDirectory() as folder:
    db=Path(folder)/"sample.db"
    plain=json.dumps({"name":"García 松本","events":[{"Minute":i,"Kind":"goal"} for i in range(1,61)]},ensure_ascii=False)
    with closing(sqlite3.connect(db)) as con:
        con.executescript("CREATE TABLE Courses(Id TEXT,Year INT,Region TEXT,Gender INT);"
                          "CREATE TABLE Fixtures(CourseId TEXT,Sequence INT,ReportJson TEXT);"
                          "INSERT INTO Courses VALUES('A',2026,'JHT',0),('B',2027,'PAL',1);")
        con.executemany("INSERT INTO Fixtures VALUES(?,?,?)",[("A",1,plain),("A",2,encode(plain)),("B",1,encode(plain)),("B",2,None)])
        con.commit()
    before=hashlib.sha256(db.read_bytes()).hexdigest()
    output=subprocess.run(["dotnet",str(ROOT/"src/Worker/bin/Debug/net10.0/Worker.dll"),"benchmark-reports",str(db),"20"],
                          capture_output=True,text=True,check=True)
    data=json.loads(output.stdout)
    assert data["Sampled"]==3 and data["CoursesWithReports"]==2 and data["EncodedBytes"]<data["OriginalJsonBytes"]
    assert data["EncodeMs"]>=0 and data["DecodeMs"]>=0
    assert hashlib.sha256(db.read_bytes()).hexdigest()==before
print("OK: medición .NET, actas Python comprimidas y JSON antiguo; origen intacto.")
