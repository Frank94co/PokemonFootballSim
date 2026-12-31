"""Regression for alpha.6: a valid Johto men's pyramid fell into the women's branch.
Usage: python tests/import-python-johto-smoke.py [dotnet executable]
Requires a built Worker; synthetic fixture uses the real catalogue and Python schema,
never the user's save.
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
    process = subprocess.run([DOTNET, str(WORKER), "import-python", str(source), str(target)], capture_output=True, text=True)
    assert process.returncode == 0, (process.stdout, process.stderr)
    return json.loads(pathlib.Path(str(target) + ".import-report.json").read_text(encoding="utf-8"))

def make_source(source):
    clubs = json.loads((ROOT.parent / "catalogo_historico_johto.json").read_text(encoding="utf-8"))["clubs"]
    assert len(clubs) == 292
    with closing(sqlite3.connect(source)) as db, db:
        db.executescript((ROOT / "tests" / "legacy-python-schema.sql").read_text(encoding="utf-8"))
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("INSERT INTO countries(id,name,code) VALUES(1,'Johto','JHT')")
        for div in range(1, 7):
            db.execute("INSERT INTO competitions(id,country_id,name,type,division,gender) VALUES(?,1,?,'LEAGUE',?,'M')", (div, f"Liga D{div}", div))
        db.execute("INSERT INTO competitions(id,country_id,name,type,division,gender) VALUES(7,1,'Copa Johto','CUP',NULL,'M')")
        for competition in range(1, 8):
            db.execute("INSERT INTO seasons(id,competition_id,name,is_finished) VALUES(?,?,'2026',0)", (competition, competition))
        groups = defaultdict(list)
        for tid, club in enumerate(clubs, 1):
            div, group = club["division"], club["group"]
            name, city = club.get("rename") or club["name"], club["city"]
            db.execute("INSERT INTO clubs(id,country_id,name,is_active) VALUES(?,1,?,1)", (tid, name))
            db.execute("INSERT INTO teams(id,country_id,name,city,club_id,catalog_key,attack,defense,gender,is_active) VALUES(?,1,?,?,?,?,65,63,'M',1)", (tid, name, city, tid, club["key"]))
            db.execute("INSERT INTO team_seasons(team_id,season_id,group_number) VALUES(?,?,?)", (tid, div, group))
            db.execute("INSERT INTO standings(season_id,team_id,played,won,drawn,lost,goals_for,goals_against,points) VALUES(?,?,0,0,0,0,0,0,0)", (div, tid))
            groups[div, group].append(tid)
            for n, pos in enumerate(POSITIONS, 1):
                db.execute("INSERT INTO players(id,team_id,first_name,last_name,position,dorsal,nationality,birth_date,overall,is_active) VALUES(?,?,?,?,?,?,'Johto','2002-01-01',65,1)", (tid * 100 + n, tid, f"Jugador {tid}", "Prueba", pos, n))
        # The import checks every pair has the expected number of fixtures.
        for (div, group), members in groups.items():
            legs = 4 if div <= 4 else 2
            for h, a in itertools.combinations(members, 2):
                for leg in range(legs):
                    home, away = (h, a) if leg % 2 == 0 else (a, h)
                    db.execute("INSERT INTO matches(season_id,home_team_id,away_team_id,matchday,round,status,notes) VALUES(?,?,?,?,'REGULAR','SCHEDULED',?)", (div, home, away, leg + 1, f"div{div}_grupo{group}"))
        for home in range(1, 65, 2):
            db.execute("INSERT INTO matches(season_id,home_team_id,away_team_id,round,status,notes) VALUES(7,?,?,'ROUND_OF_64','SCHEDULED','copa_johto_r64')", (home, home + 1))
        assert db.execute("SELECT COUNT(*) FROM matches").fetchone()[0] == 5186
        db.commit()
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]

with tempfile.TemporaryDirectory() as directory:
    base = pathlib.Path(directory)
    source = base / "johto.db"
    make_source(source)
    if "--fixture-only" in sys.argv[1:]:
        print("Fixture Python válida; prueba de importación .NET omitida.")
        sys.exit(0)
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    target = base / "converted.db"
    report = run(source, target)
    assert report["Courses"] == 1
    row = report["Detail"][0]
    assert (row["Region"], row["Gender"], row["Year"]) == ("JHT", "M", 2026)
    assert not row["ArchiveOnly"], row["Note"]
    assert (row["Teams"], row["Matches"], row["Played"], row["Players"]) == (292, 5186, 0, 7300)
    with closing(sqlite3.connect(target)) as db:
        assert db.execute("SELECT ArchiveOnly, ManagementJson IS NOT NULL FROM Courses").fetchone() == (0, 1)
        assert db.execute("SELECT COUNT(*) FROM Players").fetchone()[0] == 7300
        assert db.execute("SELECT COUNT(*) FROM Fixtures WHERE Division=0").fetchone()[0] == 32
    assert hashlib.sha256(source.read_bytes()).hexdigest() == before

    # The fix must not weaken calendar validation.
    incomplete = base / "incomplete.db"
    with closing(sqlite3.connect(source)) as original, closing(sqlite3.connect(incomplete)) as copy:
        original.backup(copy)
        copy.execute("DELETE FROM matches WHERE id=(SELECT MIN(id) FROM matches WHERE season_id=1)")
        copy.commit()
    rejected = run(incomplete, base / "incomplete-converted.db")["Detail"][0]
    assert rejected["ArchiveOnly"] and "Calendario incompatible" in rejected["Note"], rejected
    assert rejected["Players"] == 0
    print("Johto masculino: fase 0, 292 clubes, 7300 jugadores y 5186 partidos; calendario incompleto rechazado.")
