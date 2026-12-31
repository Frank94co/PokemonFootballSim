"""Integration fixture for the one-way SQLite importer; Python standard library only.
Usage: python tests/import-python-smoke.py [dotnet executable]
Requires the Worker already built; uses a temporary directory, never the real DB.
Pass --fixture-only to verify the synthetic source and cleanup without .NET.
"""
from contextlib import closing
import sys, sqlite3, tempfile, pathlib, json, subprocess, hashlib, os
root=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from sqlite_storage import decode
dn=sys.argv[1] if len(sys.argv)>1 else 'dotnet'
worker=root/'src/Worker/bin/Debug/net10.0/Worker.dll'
def run(*args,ok=True,env=None):
    p=subprocess.run([dn,str(worker),*map(str,args)],capture_output=True,text=True,env=env)
    if (p.returncode==0)!=ok:raise AssertionError((p.returncode,p.stdout,p.stderr))
    return p
def make_source(source):
    # A versioned schema, never the mutable football_league.db from a checkout.
    with closing(sqlite3.connect(source)) as db, db:
        db.executescript((root/'tests'/'legacy-python-schema.sql').read_text(encoding='utf-8'))
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("INSERT INTO countries(id,name,code) VALUES(1,'Johto','JHT')")
        db.execute("INSERT INTO competitions(id,country_id,name,type,division,gender) VALUES(1,1,'Liga Johto femenina','LEAGUE',1,'F'),(2,1,'Copa Johto femenina','CUP',NULL,'F')")
        db.execute("INSERT INTO seasons(id,competition_id,name,is_finished) VALUES(1,1,'2026',1),(2,2,'2026',1),(3,1,'2027',0),(4,2,'2027',0)")
        positions=['GK']+['DEF']*4+['MID']*4+['FWD']*2+['GK']+['DEF']*3+['MID']*4+['FWD']*3+['MID','FWD','MID']
        for t in range(1,9):
            db.execute("INSERT INTO clubs(id,country_id,name,is_active) VALUES(?,1,?,1)",(t,f'Club {t}'))
            db.execute("INSERT INTO teams(id,country_id,name,city,club_id,attack,defense,gender,is_active) VALUES(?,1,?,'Malva',?,65,63,'F',1)",(t,f'Club {t}',t))
            for s in (1,3):
                db.execute("INSERT INTO team_seasons(team_id,season_id,group_number) VALUES(?,?,1)",(t,s))
                db.execute("INSERT INTO standings(season_id,team_id,played,won,drawn,lost,goals_for,goals_against,points) VALUES(?,?,?,?,?,?,?,?,?)",(s,t,28 if s==1 else 0,0,28 if s==1 else 0,0,28 if s==1 else 0,28 if s==1 else 0,28 if s==1 else 0))
            db.execute("INSERT INTO team_finances VALUES(?,?)",(t,123456+t))
            for n,pos in enumerate(positions,1):
                pid=t*100+n
                db.execute("INSERT INTO players(id,team_id,first_name,last_name,position,dorsal,nationality,birth_date,overall,is_active) VALUES(?,?,?,?,?,?, 'Johto','2002-01-01',65,1)",(pid,t,f'Futbolista {pid}','Prueba',pos,n))
                db.execute("INSERT INTO player_contracts(player_id,team_id,start_year,end_year,annual_wage,status) VALUES(?,?,2026,2029,1234,'active')",(pid,t))
        seq=0
        for season in (1,3):
            for h in range(1,9):
                for a in range(1,9):
                    if h==a:continue
                    for leg in range(2):
                        seq+=1
                        db.execute("INSERT INTO matches(id,season_id,home_team_id,away_team_id,matchday,round,status,scheduled_at,home_score,away_score,notes) VALUES(?,?,?,?,?,'REGULAR',?,'2026-01-01',?,?,'div1_grupo1')",(seq,season,h,a,leg+1,'FINISHED' if season==1 else 'SCHEDULED',1 if season==1 else None,1 if season==1 else None))
        sides=[{'team_id':t,'formation':'4-4-2','starters':[{'id':t*100+n,'name':f'Histórica {t*100+n}','position':pos,'number':n} for n,pos in enumerate(positions[:11],1)],'bench':[]} for t in (1,2)]
        seq+=1
        db.execute("INSERT INTO matches(id,season_id,home_team_id,away_team_id,round,status,home_score,away_score,notes,lineup_payload) VALUES(?,2,1,2,'FINAL','FINISHED',1,1,'Final|pen|4-2',?)",(seq,json.dumps(sides)))
        db.execute("INSERT INTO match_events(match_id,player_id,team_id,type,minute) VALUES(?,101,1,'GOAL',5)",(seq,))
        db.execute("INSERT INTO match_events(match_id,player_id,team_id,type,minute) VALUES(?,201,2,'GOAL',9)",(seq,))
        edition={'kind':'clubs','gender':'F','year':2027,'seed':17,'domestic_seasons':{'JHT':'2026'},'tournaments':{'CL':{'entrants':[{'id':1,'name':'Club 1','region':'JHT','attack':65,'defense':63},{'id':2,'name':'Club 2','region':'JHT','attack':65,'defense':63}],'champion':1,'runner_up':2,'matches':[{'home':1,'away':2,'home_score':2,'away_score':0,'date':'2027-06-01','stage':'Final'}],'club_points':{'1':3,'2':1}}}}
        db.execute("INSERT INTO fifp_editions(kind,gender,year,payload) VALUES('clubs','F',2027,?)",(json.dumps(edition),))
        historical_final=seq
        for h in range(1,9,2):
            seq+=1
            db.execute("INSERT INTO matches(id,season_id,home_team_id,away_team_id,round,status,notes) VALUES(?,4,?,?,'QUARTERFINAL','SCHEDULED','copa_johto_f')",(seq,h,h+1))
        db.commit()
        assert db.execute("PRAGMA foreign_key_check").fetchall()==[]
        assert db.execute("PRAGMA quick_check").fetchall()==[("ok",)]
    return historical_final

with tempfile.TemporaryDirectory() as directory:
    tmp=pathlib.Path(directory); source=tmp/'legacy.db'; target=tmp/'converted.db'
    historical_final=make_source(source)
    if '--fixture-only' in sys.argv[1:]:
        with closing(sqlite3.connect(source)) as db:
            assert db.execute("SELECT count(*) FROM matches").fetchone()[0]==229
            assert db.execute("SELECT count(*) FROM players").fetchone()[0]==200
            assert db.execute("SELECT lineup_payload FROM matches WHERE id=?",(historical_final,)).fetchone()[0]
        print("Fixture Python válida: 229 partidos, 200 jugadores y acta histórica.")
        sys.exit(0)
    before=hashlib.sha256(source.read_bytes()).hexdigest()
    run('import-python',source,target,'--dry-run')
    assert not target.exists() and not pathlib.Path(str(target)+'.python-archive.db').exists()
    run('import-python',source,target)
    with closing(sqlite3.connect(target)) as migrated:
        assert migrated.execute('SELECT Year,ArchiveOnly FROM Courses ORDER BY Year').fetchall()==[(2026,1),(2027,0)]
        assert migrated.execute('SELECT count(*) FROM Fixtures').fetchone()[0]==229
        assert migrated.execute('SELECT count(*) FROM Players').fetchone()[0]==200
        assert migrated.execute('SELECT count(*) FROM FifpEditions').fetchone()[0]==1
        assert json.loads(decode(migrated.execute('SELECT Payload FROM FifpEditions').fetchone()[0]))['Year']==2027
        score=migrated.execute('SELECT HomeGoals,AwayGoals,HomePenalties,AwayPenalties,ReportJson FROM Fixtures WHERE LegacyMatchId=?',(historical_final,)).fetchone()
        assert score[:4]==(1,1,4,2) and 'Hist' in decode(score[4])
        state=json.loads(decode(migrated.execute('SELECT ManagementJson FROM Courses WHERE Year=2027').fetchone()[0]))
        assert state['Funds']['PY-JHT-T-1']['Balance']==123457
        assert state['Contracts']['PY-P-101']['Wage']==1234
    assert hashlib.sha256(source.read_bytes()).hexdigest()==before
    assert pathlib.Path(str(target)+'.python-archive.db').exists()
    assert pathlib.Path(str(target)+'.import-report.json').exists()
    run('import-python',source,target,ok=False)
    env=os.environ.copy();env['ConnectionStrings__Football']=f'Data Source={target}'
    run('JHT','F','2026','2026',ok=False,env=env)
    run('JHT','F','2027','2026',env=env)
    with closing(sqlite3.connect(target)) as migrated:
        assert migrated.execute('SELECT Status FROM Courses WHERE Year=2027').fetchone()[0]==1
        assert migrated.execute('SELECT count(*) FROM Fixtures WHERE LegacyMatchId>? AND HomeGoals IS NOT NULL',(historical_final,)).fetchone()[0]==4
        assert migrated.execute('SELECT HomeGoals,AwayGoals FROM Fixtures WHERE LegacyMatchId=?',(historical_final,)).fetchone()==(1,1)
    run('advance','JHT','F','2027',env=env)
    with closing(sqlite3.connect(target)) as migrated:assert migrated.execute('SELECT count(*) FROM Courses WHERE Year=2028 AND ArchiveOnly=0').fetchone()[0]==1
    assert hashlib.sha256(source.read_bytes()).hexdigest()==before
print('Importación SQLite: diagnóstico, archivo, historia, FIFP, salarios, protección y continuación OK.')
