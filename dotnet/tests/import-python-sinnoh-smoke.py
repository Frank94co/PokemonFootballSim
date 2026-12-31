"""Regression: import the territorial last-tier flexibility of Sinnoh.
Usage: python tests/import-python-sinnoh-smoke.py [dotnet executable].
The Worker must be built; all data is synthetic and temporary.
"""
import hashlib
import itertools
import json
import pathlib
import sqlite3
import subprocess
import sys
import tempfile
from collections import defaultdict
from contextlib import closing

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOTNET = sys.argv[1] if len(sys.argv) > 1 else "dotnet"
WORKER = ROOT / "src/Worker/bin/Debug/net10.0/Worker.dll"
POSITIONS = ["GK"] + ["DEF"] * 4 + ["MID"] * 4 + ["FWD"] * 2 + ["GK"] + ["DEF"] * 3 + ["MID"] * 4 + ["FWD"] * 3 + ["MID", "FWD", "MID"]

def run(source, target):
    p = subprocess.run([DOTNET, str(WORKER), "import-python", str(source), str(target)], capture_output=True, text=True)
    assert p.returncode == 0, (p.stdout, p.stderr)
    return json.loads(pathlib.Path(str(target) + ".import-report.json").read_text(encoding="utf-8"))["Detail"][0]

def make_source(source):
    catalog = json.loads((ROOT.parent / "catalogo_sinnoh.json").read_text(encoding="utf-8"))["teams"]
    clubs = [t for t in catalog if t["gender"] == "F"]
    assert len(clubs) == 78
    # Swap the divisions of a western D3 club and an eastern D1 club.
    # D2 remains 12+12, D3 becomes 19 west and 21 east.
    w = next(t for t in clubs if t["division"] == 3 and t["side"] == "W")
    e = next(t for t in clubs if t["division"] == 1 and t["side"] == "E")
    w["division"], w["group"], e["division"] = 1, 1, 3
    for side, start in (("W", 1), ("E", 3)):
        members = [t for t in clubs if t["division"] == 3 and t["side"] == side]
        first = (len(members) + 1) // 2
        for i, t in enumerate(members):
            t["group"] = start if i < first else start + 1
    with closing(sqlite3.connect(source)) as db, db:
        db.executescript((ROOT / "tests" / "legacy-python-schema.sql").read_text(encoding="utf-8"))
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("INSERT INTO countries(id,name,code) VALUES(1,'Sinnoh','SIN')")
        for div in range(1, 4):
            db.execute("INSERT INTO competitions(id,country_id,name,type,division,gender) VALUES(?,1,?,'LEAGUE',?,'F')", (div, f"Liga D{div}", div))
            db.execute("INSERT INTO seasons(id,competition_id,name,is_finished) VALUES(?,?,'2026',0)", (div, div))
        groups = defaultdict(list)
        for tid, club in enumerate(clubs, 1):
            d, g = club["division"], club["group"]
            db.execute("INSERT INTO clubs(id,country_id,name,is_active) VALUES(?,1,?,1)", (tid, club["name"]))
            db.execute("INSERT INTO teams(id,country_id,name,city,club_id,catalog_key,territory,attack,defense,gender,is_active) VALUES(?,1,?,?,?,?,?,65,63,'F',1)", (tid, club["name"], club["city"], tid, club["team_id"], club["territory"]))
            db.execute("INSERT INTO team_seasons(team_id,season_id,group_number,side) VALUES(?,?,?,?)", (tid, d, g, club["side"]))
            db.execute("INSERT INTO standings(season_id,team_id,played,won,drawn,lost,goals_for,goals_against,points) VALUES(?,?,0,0,0,0,0,0,0)", (d, tid))
            groups[d, g].append(tid)
            for n, pos in enumerate(POSITIONS, 1):
                db.execute("INSERT INTO players(id,team_id,first_name,last_name,position,dorsal,nationality,birth_date,overall,is_active) VALUES(?,?,?,?,?,?,'Sinnoh','2002-01-01',65,1)", (tid * 100 + n, tid, f"Jugadora {tid}", "Prueba", pos, n))
        for (d, g), members in groups.items():
            for h, a in itertools.combinations(members, 2):
                for leg, (home, away) in enumerate(((h, a), (a, h)), 1):
                    db.execute("INSERT INTO matches(season_id,home_team_id,away_team_id,matchday,round,status,notes) VALUES(?,?,?,?,'REGULAR','SCHEDULED',?)", (d, home, away, leg, f"div{d}_grupo{g}"))
        assert [len(groups[3, g]) for g in range(1, 5)] == [10, 9, 11, 10]
        assert db.execute("SELECT COUNT(*) FROM matches").fetchone()[0] == 808
        db.commit()
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]

with tempfile.TemporaryDirectory() as directory:
    base = pathlib.Path(directory)
    source = base / "sinnoh.db"
    make_source(source)
    if "--fixture-only" in sys.argv[1:]:
        print("Fixture Python válida; prueba de importación .NET omitida.")
        sys.exit(0)
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    target = base / "converted.db"
    row = run(source, target)
    assert not row["ArchiveOnly"], row["Note"]
    assert (row["Teams"], row["Matches"], row["Played"], row["Players"]) == (78, 808, 0, 1950)
    with closing(sqlite3.connect(target)) as db:
        assert db.execute("SELECT ArchiveOnly, ManagementJson IS NOT NULL FROM Courses").fetchone() == (0, 1)
        assert db.execute("SELECT COUNT(*) FROM Players").fetchone()[0] == 1950
    assert hashlib.sha256(source.read_bytes()).hexdigest() == before
    for kind in ("side", "calendar"):
        invalid = base / (kind + ".db")
        with closing(sqlite3.connect(source)) as original, closing(sqlite3.connect(invalid)) as copy:
            original.backup(copy)
            if kind == "side":
                copy.execute("UPDATE team_seasons SET side='E' WHERE id=(SELECT MIN(id) FROM team_seasons WHERE season_id=3 AND group_number=1)")
            else:
                copy.execute("DELETE FROM matches WHERE id=(SELECT MIN(id) FROM matches WHERE season_id=3)")
            copy.commit()
        rejected = run(invalid, base / (kind + "-converted.db"))
        assert rejected["ArchiveOnly"] and rejected["Players"] == 0, rejected
        assert ("Este/Oeste" if kind == "side" else "Calendario incompatible") in rejected["Note"], rejected
    print("Sinnoh: reparto flexible aceptado, y adscripción cruzada/calendario incompleto rechazados.")
