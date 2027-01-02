"""Run after dotnet build. Uses an isolated SQLite DB, not the user's save."""
from contextlib import closing
import html
import json
import http.cookiejar
import os
import pathlib
import re
import secrets
import shutil
import socket
import sqlite3
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[1]
DLL = ROOT / "src/Web/bin/Debug/net10.0/Web.dll"
assert DLL.exists(), "Ejecuta dotnet build antes de esta prueba."

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def client():
    return urllib.request.build_opener(NoRedirect(), urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

def request(browser, url, data=None, headers=None):
    encoded = urllib.parse.urlencode(data).encode() if data is not None else None
    try:
        response = browser.open(urllib.request.Request(url,data=encoded,headers=headers or {}), timeout=30)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        return response.status, response.read().decode("utf-8", errors="replace"), response.headers

def token(page):
    match = re.search(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"', page)
    assert match, "Falta token antifalsificación"
    return html.unescape(match.group(1))

def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]

def wait_ready(process, base):
    for _ in range(100):
        assert process.poll() is None, "El servidor terminó durante el arranque."
        try:
            if request(client(), base+"/healthz")[0] == 200:
                return
        except OSError:
            pass
        time.sleep(.2)
    raise AssertionError("No se alcanzó healthz")

with tempfile.TemporaryDirectory(prefix="pfs-alpha121-") as tmp:
    folder = pathlib.Path(tmp)
    db = folder / "test.db"
    backup = folder / "backup.db"
    password = secrets.token_urlsafe(24)
    hashed = subprocess.run(["dotnet", str(DLL), "--hash-admin-password"], input=password+"\n",
        capture_output=True, text=True, check=True).stdout.strip()
    env = {k:v for k,v in os.environ.items() if not k.startswith(("Site__", "ConnectionStrings__", "Database__", "PublicLab__", "Backups__"))}
    env.update({"ASPNETCORE_ENVIRONMENT":"Development","DOTNET_ENVIRONMENT":"Development",
        "Site__Mode":"Public","Site__AllowInsecureLoopback":"true","Site__AdminUser":"smoke",
        "Site__AdminPasswordHash":hashed,"Site__KeysDirectory":str(folder/"keys"),
        "ConnectionStrings__Football":f"Data Source={db}","Database__Provider":"Sqlite",
        "PublicLab__Enabled":"true","Backups__Enabled":"true","Backups__Directory":str(folder/"automatic"),
        "Backups__IntervalHours":"24","Backups__Keep":"2"})
    p = port()
    base = f"http://127.0.0.1:{p}"
    env["ASPNETCORE_URLS"] = base
    log = folder/"server.log"
    with log.open("w") as output:
        process = subprocess.Popen(["dotnet",str(DLL)],env=env,stdout=output,stderr=subprocess.STDOUT)
        try:
            wait_ready(process,base)
            anon = client()
            status,landing,_=request(anon,base+"/")
            assert status==200 and "El fútbol de nueve regiones" in landing and 'id="federaciones"' in landing
            assert landing.count('class="portal-region"')==9 and "Sin cursos" in landing
            assert "Simular todas las regiones" not in landing
            status,search_page,_=request(anon,base+"/?handler=Search")
            assert status==200 and "Buscador de clubes y futbolistas" in search_page
            assert "Simular curso" not in search_page
            status, page, _ = request(anon,base+"/?region=ALO")
            assert status==200 and "Inicializar Alola" not in page
            assert "Simular todas las regiones" not in request(anon,base+"/Fifp")[1]
            assert request(anon,base+"/Jobs")[0] in (302,401,403)
            for route in ("/Admin/Control","/Admin/Control?handler=Diagnostics","/Admin/Control?handler=Backup&name=missing.db"):
                assert request(anon,base+route)[0] in (302,401,403),route
            assert request(anon,base+"/Admin/Control?handler=Maintenance",{"enabled":"true"})[0]==403
            assert request(anon,base+"/Jobs?handler=Markets")[0] in (302,401,403)
            for route in ("/?handler=Initialize","/?handler=Advance","/?handler=Step","/?handler=Simulate","/Fifp?handler=Simulate","/Jobs?handler=Global","/Jobs?handler=Lab","/Jobs?handler=Cancel"):
                assert request(anon,base+route,{})[0]==403,route
            with closing(sqlite3.connect(db)) as con:
                assert con.execute("select count(*) from Courses").fetchone()[0]==0
            # Wait for the hosted scheduler's first verified backup (no manual trigger).
            for _ in range(360):
                automatic=list((folder/"automatic").glob("pfs-auto-*.db"))
                if automatic:break
                time.sleep(.25)
            assert automatic,"El scheduler no creó una copia: "+log.read_text(errors="replace")[-3000:]
            with closing(sqlite3.connect(automatic[0])) as con:
                assert con.execute("PRAGMA quick_check").fetchone()[0]=="ok"
            # Public Lab has CSRF, strict server-side limits, one active run,
            # capability cookie and no writes to either C# courses or job history.
            visitor=client()
            status,lab_page,_=request(visitor,base+"/Lab")
            assert status==200
            configuration={"region":"ALO","gender":"F","seasons":"1","seed":"2026"}
            assert request(visitor,base+"/Lab?handler=Start",configuration)[0]==400
            invalid=dict(configuration,seasons="6",__RequestVerificationToken=token(lab_page))
            assert request(visitor,base+"/Lab?handler=Start",invalid)[0]==400
            for _ in range(40):
                status,lab_page,_=request(visitor,base+"/Lab")
                status,_,headers=request(visitor,base+"/Lab?handler=Start",dict(configuration,__RequestVerificationToken=token(lab_page)))
                if status==302:break
                assert status==429,status
                time.sleep(.5)
            assert status==302,status
            assert any(value.lower().startswith("pfs.lab=") and "httponly" in value.lower() for value in headers.get_all("Set-Cookie",[])), "Falta cookie privada del laboratorio"
            assert request(client(),base+"/Lab?handler=Download")[0]==404
            for _ in range(120):
                status,body,_=request(visitor,base+"/Lab?handler=Download")
                if status==200:break
                assert status==404,status
                time.sleep(.25)
            assert status==200
            public_report=json.loads(body)
            assert len(public_report["Runs"][0]["Seasons"])==1
            assert request(client(),base+"/Lab?handler=Download")[0]==404
            status,lab_page,_=request(visitor,base+"/Lab")
            assert request(visitor,base+"/Lab?handler=Start",dict(configuration,__RequestVerificationToken=token(lab_page)))[0]==429
            with closing(sqlite3.connect(db)) as con:
                assert con.execute("SELECT count(*) FROM Courses").fetchone()[0]==0
                assert con.execute("SELECT count(*) FROM SimulationJobs").fetchone()[0]==0
            # A rejected login must not authenticate even when the password is valid.
            login_route=base+"/Admin/Login?ReturnUrl=%2FAdmin%2FGames"
            status,_,headers=request(anon,login_route,{"UserName":"smoke","Password":password})
            assert status==303,status
            recovery=urllib.parse.urlsplit(headers["Location"])
            assert recovery.path=="/Admin/Login" and urllib.parse.parse_qs(recovery.query)=={"sessionChanged":["1"],"ReturnUrl":["/Admin/Games"]}
            assert request(anon,base+"/Jobs")[0] in (302,401,403)
            _,page,headers=request(anon,base+headers["Location"])
            assert "La sesión cambió" in page
            assert any(c.name=="PFS.Csrf.v2" for h in anon.handlers if isinstance(h,urllib.request.HTTPCookieProcessor) for c in h.cookiejar)
            csrf=token(page)
            assert request(anon,base+"/Admin/Login",{"UserName":"smoke","Password":"wrong","__RequestVerificationToken":csrf})[0]==200
            assert request(anon,base+"/Jobs")[0] in (302,401,403)
            _,page,_=request(anon,base+"/Admin/Login")
            csrf=token(page)
            status,_,headers=request(anon,base+"/Admin/Login",{"UserName":"smoke","Password":password,
                "ReturnUrl":"https://example.org/","__RequestVerificationToken":csrf})
            assert status==302 and not headers.get("Location","").startswith("https://example.org")
            assert any(value.lower().startswith("pfs.admin.v2=") and "samesite=lax" in value.lower() and "httponly" in value.lower() for value in headers.get_all("Set-Cookie",[]))
            # Same cookie jar, anonymous login token, now authenticated identity.
            # Reproduces the claims-based mismatch reported after a deployment.
            status,_,headers=request(anon,login_route,{"UserName":"smoke","Password":password,"__RequestVerificationToken":csrf})
            assert status==303 and "sessionChanged=1" in headers["Location"]
            assert request(anon,base+"/Jobs")[0]==200
            if os.environ.get("PFS_BROWSER_TEST")=="true":
                status,rendered,_=request(anon,base+"/Fifp")
                assert status==200
                fixture=folder/"fifp-rendered.html";fixture.write_text(rendered,encoding="utf-8")
                subprocess.run(["python3",str(ROOT/"tests/mobile-layout-smoke.py"),str(fixture),str(ROOT/"src/Web/wwwroot/style.css")],check=True)
            status,control_page,_=request(anon,base+"/Admin/Control")
            assert status==200 and "Centro de control" in control_page and "Memoria del proceso" in control_page
            status,diagnostics,_=request(anon,base+"/Admin/Control?handler=Diagnostics")
            diagnostics=json.loads(diagnostics)
            assert status==200 and diagnostics["schemaVersion"]==1 and diagnostics["resources"]["workingSet"]>0
            assert diagnostics["applicationVersion"].split("+",1)[0]=="2.1.0", diagnostics.get("applicationVersion")
            assert 'data-application-version="2.1.0' in control_page
            assert diagnostics["backupKeep"]==2 and not diagnostics["maintenance"]
            assert str(folder) not in json.dumps(diagnostics) and hashed not in json.dumps(diagnostics)
            name=diagnostics["backups"][0]["name"]
            route=base+"/Admin/Control?"+urllib.parse.urlencode({"handler":"Backup","name":name})
            assert request(client(),route)[0] in (302,401,403)
            with anon.open(route,timeout=30) as response:
                assert response.status==200 and response.headers["Cache-Control"]=="no-store"
                saved=folder/"downloaded.db"
                with saved.open("wb") as target:shutil.copyfileobj(response,target)
            with closing(sqlite3.connect(saved)) as con:assert con.execute("PRAGMA quick_check").fetchone()[0]=="ok"
            assert request(anon,base+"/Admin/Control?handler=Backup&name=..%2Ftest.db")[0]==404
            bad_status,bad_page,bad_headers=request(anon,base+"/Admin/Control?handler=Maintenance",{"enabled":"true"})
            assert bad_status==400 and "Solicitud no válida (400)" in bad_page and "no-store" in bad_headers["Cache-Control"]
            assert 'href="/Fifp"' in bad_page
            assert request(anon,base+"/Fifp")[0]==200
            assert request(anon,base+"/Admin/Control?handler=Maintenance",{"enabled":"true","__RequestVerificationToken":token(control_page)})[0]==302
            assert request(client(),base+"/Fifp")[0]==503
            assert request(client(),base+"/Lab?handler=Start",configuration)[0]==503
            assert request(client(),base+"/Admin/Login")[0]==200
            assert request(client(),base+"/healthz")[0]==200
            status,control_page,_=request(anon,base+"/Admin/Control")
            assert status==200 and "Reabrir sitio" in control_page
            assert request(anon,base+"/Admin/Control?handler=Maintenance",{"enabled":"false","__RequestVerificationToken":token(control_page)})[0]==302
            assert request(client(),base+"/Fifp")[0]==200
            assert request(anon,base+"/?handler=Initialize",{"region":"ALO","gender":"F","year":"2026","seed":"2026"})[0]==400
            status,page,_=request(anon,base+"/?region=ALO")
            assert status==200 and "Inicializar Alola" in page
            assert re.search(r'/style\.css\?v=[^"]+',page), "CSS sin versión"
            # Initialization may contend with the first scheduled backup
            # immediately after maintenance is disabled. Retry only an
            # explicitly rejected (no-write) operation, never a committed POST.
            for attempt in range(40):
                status,_,headers=request(anon,base+"/?handler=Initialize",{"region":"ALO","gender":"F","year":"2026","seed":"2026","__RequestVerificationToken":token(page)})
                assert status==302,status
                with closing(sqlite3.connect(db)) as con:
                    count=con.execute("select count(*) from Courses").fetchone()[0]
                if count==1:break
                assert count==0,count
                status,page,_=request(anon,urllib.parse.urljoin(base,headers["Location"]))
                assert status==200 and any(msg in html.unescape(page) for msg in ("Otra operación de simulación está activa","Hay una ejecución en cola o activa")),(html.unescape(page)[-5000:],log.read_text(errors="replace")[-5000:])
                time.sleep(.25)
            assert count==1,log.read_text(errors="replace")[-5000:]
            # Public portal discovers actual rows without loading match reports.
            with closing(sqlite3.connect(db)) as con:
                club_name=con.execute("SELECT Name FROM Teams ORDER BY TeamId LIMIT 1").fetchone()[0]
                first,last=con.execute("SELECT FirstName,LastName FROM Players ORDER BY Id LIMIT 1").fetchone()
            visitor_portal=client()
            status,landing,_=request(visitor_portal,base+"/")
            assert status==200 and "2026" in landing and 'class="portal-branch"' in landing
            assert "Inicializar Alola" not in landing
            def search(q,**kwargs):
                return request(visitor_portal,base+"/?"+urllib.parse.urlencode({"handler":"Search","q":q,**kwargs}))
            status,club_results,_=search(club_name[:60],scope="ALO",branch="F",year=2026)
            assert status==200 and 'data-kind="club"' in club_results and "/ClubHistory?" in club_results
            status,player_results,_=search((first+" "+last)[:60],scope="ALO",branch="F",year=2026)
            assert status==200 and 'data-kind="player"' in player_results and "/Career?" in player_results
            status,escaped,_=search("%%")
            assert status==200 and 'data-kind="club"' not in escaped and 'data-kind="player"' not in escaped
            assert "Selecciona una región" in html.unescape(search("a",scope="INVALID")[1])
            assert 'data-kind="club"' not in search("a")[1]
            if os.environ.get("PFS_BROWSER_TEST")=="true":
                for label,rendered in (("portal",landing),("search",player_results)):
                    fixture=folder/(label+"-rendered.html")
                    fixture.write_text(rendered,encoding="utf-8")
                    subprocess.run(["python3",str(ROOT/"tests/mobile-layout-smoke.py"),str(fixture),str(ROOT/"src/Web/wwwroot/style.css"),label],check=True)
            subprocess.run(["dotnet",str(DLL),"--backup-sqlite",str(db),str(backup)],check=True)
            with closing(sqlite3.connect(backup)) as con:
                assert con.execute("pragma quick_check").fetchone()[0]=="ok"
                assert con.execute("select count(*) from Courses").fetchone()[0]==1
            assert subprocess.run(["dotnet",str(DLL),"--backup-sqlite",str(db),str(backup)],capture_output=True).returncode!=0
            rotation=folder/"rotation";rotation.mkdir()
            manual=rotation/"manual.db";shutil.copyfile(backup,manual)
            for stamp in ("20000101T000000000Z","20000102T000000000Z"):
                shutil.copyfile(backup,rotation/f"pfs-auto-{stamp}.db")
            subprocess.run(["dotnet",str(DLL),"--backup-rotate",str(db),str(rotation),"2"],check=True)
            retained=sorted(rotation.glob("pfs-auto-*.db"))
            assert len(retained)==2 and manual.exists()
            assert not (rotation/"pfs-auto-20000101T000000000Z.db").exists()
            with closing(sqlite3.connect(retained[-1])) as con:
                assert con.execute("PRAGMA quick_check").fetchone()[0]=="ok"
                assert con.execute("SELECT count(*) FROM Courses").fetchone()[0]==1
            assert subprocess.run(["dotnet",str(DLL),"--backup-rotate",str(folder/"missing.db"),str(rotation),"1"],capture_output=True).returncode!=0
            assert sorted(rotation.glob("pfs-auto-*.db"))==retained and manual.exists()
            other_env=dict(env,ASPNETCORE_URLS=f"http://127.0.0.1:{port()}")
            other=subprocess.Popen(["dotnet",str(DLL)],env=other_env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                assert other.wait(timeout=12)!=0,"Segundo host abrió la misma base"
            finally:
                if other.poll() is None: other.kill();other.wait()
            # A regional lab records performance, but must not alter the real
            # (here synthetic) season tables.
            status,page,_=request(anon,base+"/Jobs")
            assert status==200
            status,_,headers=request(anon,base+"/Jobs?handler=Lab",{
                "region":"ALO","gender":"F","year":"2026","seed":"2026","seasons":"1","runs":"1",
                "__RequestVerificationToken":token(page)})
            assert status==302, status
            for _ in range(240):
                with closing(sqlite3.connect(db)) as con:
                    job=con.execute("SELECT Id,Status,Error,PerformanceJson FROM SimulationJobs WHERE Kind='lab'").fetchone()
                if job and job[1] not in ("queued","running"):
                    break
                time.sleep(.5)
            assert job and job[1]=="completed",job
            metrics=json.loads(job[3])
            assert metrics["SchemaVersion"]==1 and metrics["Total"]["WallMs"]>0
            assert any("Motor de partidos" in phase["Phase"] for phase in metrics["Phases"])
            status,body,_=request(anon,base+"/Jobs?"+urllib.parse.urlencode({"handler":"Download","id":job[0],"format":"performance"}))
            assert status==200 and json.loads(body)["SchemaVersion"]==1
            assert "Rendimiento de la ejecución" in request(anon,base+"/Jobs?id="+job[0])[1]
            assert request(client(),base+"/Jobs?"+urllib.parse.urlencode({"handler":"Download","id":job[0],"format":"performance"}))[0] in (302,401,403)
            with closing(sqlite3.connect(db)) as con:
                assert con.execute("SELECT count(*) FROM Courses").fetchone()[0]==1
            # Historical archive: verify a real completed Alola season against SQLite.
            with closing(sqlite3.connect(db)) as con:
                cid=con.execute("SELECT Id FROM Courses WHERE Region='ALO' AND Gender=1").fetchone()[0]
            _,page,_=request(anon,base+"/?course="+cid)
            assert "Simular jornada 1" in html.unescape(page)
            with closing(sqlite3.connect(db)) as con:
                revision=con.execute("SELECT Revision FROM Courses WHERE Id=?",(cid,)).fetchone()[0]
            step={"course":cid,"revision":revision,"__RequestVerificationToken":token(page)}
            assert request(anon,base+"/?handler=Step",step)[0]==302
            with closing(sqlite3.connect(db)) as con:
                assert con.execute("SELECT Status,Revision FROM Courses WHERE Id=?",(cid,)).fetchone()==(0,revision+1)
                published=con.execute("SELECT Sequence,HomeGoals,AwayGoals,ReportJson FROM Fixtures WHERE CourseId=? AND HomeGoals IS NOT NULL ORDER BY Sequence",(cid,)).fetchall()
                assert len(published)>0
                assert con.execute("SELECT DISTINCT Matchday FROM Fixtures WHERE CourseId=? AND HomeGoals IS NOT NULL",(cid,)).fetchall()==[(1,)]
                assert con.execute("SELECT SUM(Played) FROM Standings WHERE CourseId=?",(cid,)).fetchone()[0]==2*len(published)
            assert request(anon,base+"/?handler=Step",step)[0]==302
            with closing(sqlite3.connect(db)) as con:
                assert con.execute("SELECT Revision FROM Courses WHERE Id=?",(cid,)).fetchone()[0]==revision+1
                assert con.execute("SELECT Sequence,HomeGoals,AwayGoals,ReportJson FROM Fixtures WHERE CourseId=? AND HomeGoals IS NOT NULL ORDER BY Sequence",(cid,)).fetchall()==published
            status,partial,_=request(client(),base+"/?course="+cid)
            assert status==200 and "En curso" in partial and "Simular jornada" not in partial
            assert "En curso" in request(client(),base+"/")[1]
            # Reopen the real database in another process before resuming.
            process.terminate()
            process.wait(timeout=15)
            process=subprocess.Popen(["dotnet",str(DLL)],env=env,stdout=output,stderr=subprocess.STDOUT)
            wait_ready(process,base)
            _,page,_=request(anon,base+"/?course="+cid)
            assert "Simular jornada 2" in html.unescape(page)
            assert request(anon,base+"/?handler=Simulate",{"course":cid,"__RequestVerificationToken":token(page)})[0]==302
            with closing(sqlite3.connect(db)) as con:
                assert con.execute("SELECT Status FROM Courses WHERE Id=?",(cid,)).fetchone()[0]==1
                count=con.execute("SELECT COUNT(*) FROM Fixtures WHERE CourseId=? AND Division=1 AND HomeGoals IS NOT NULL AND AwayGoals IS NOT NULL",(cid,)).fetchone()[0]
                actual=con.execute("SELECT TeamId,Points,Played FROM Standings WHERE CourseId=? AND Division=1 AND Played>0 ORDER BY Points DESC,TeamId",(cid,)).fetchall()
                assert count>0 and len(actual)>1
                assert con.execute("SELECT Sequence,HomeGoals,AwayGoals,ReportJson FROM Fixtures WHERE CourseId=? AND Matchday=1 AND Division>0 ORDER BY Sequence",(cid,)).fetchall()==published
            # A past matchday must show the score-derived standings, not the final table.
            with closing(sqlite3.connect(db)) as con:
                early=con.execute("SELECT HomeId,AwayId,HomeGoals,AwayGoals FROM Fixtures WHERE CourseId=? AND Division=1 AND Matchday=1",(cid,)).fetchall()
                lastday=con.execute("SELECT MAX(Matchday) FROM Fixtures WHERE CourseId=? AND Division=1",(cid,)).fetchone()[0]
                saved=con.execute("SELECT TeamId,Points,Played FROM Standings WHERE CourseId=? ORDER BY TeamId",(cid,)).fetchall()
            expected={tid:[0,0] for tid,_,_ in saved}
            for h,a,hg,ag in early:
                expected[h][0]+=3 if hg>ag else 1 if hg==ag else 0
                expected[a][0]+=3 if ag>hg else 1 if hg==ag else 0
                expected[h][1]+=1;expected[a][1]+=1
            def league(day=None):
                route=base+"/?"+urllib.parse.urlencode({"course":cid,**({"day":day} if day else {})})
                status,page,_=request(client(),route)
                assert status==200,(status,log.read_text(errors="replace")[-3500:])
                rows={html.unescape(tid):(int(pts),int(pj)) for tid,pts,pj in re.findall(r'data-standing-club="([^"]+)" data-points="(\d+)" data-played="(\d+)"',page)}
                return html.unescape(page),rows
            page,early_rows=league(1)
            assert early_rows=={k:tuple(v) for k,v in expected.items()} and "Clasificación tras la jornada 1" in page
            assert "mark-CL" not in page and "mark-down" not in page
            page,final_rows=league()
            assert final_rows=={tid:(pts,pj) for tid,pts,pj in saved} and f"Clasificación actual · jornada {lastday}" in page
            with closing(sqlite3.connect(db)) as con:
                assert con.execute("SELECT TeamId,Points,Played FROM Standings WHERE CourseId=? ORDER BY TeamId",(cid,)).fetchall()==saved
            def archive(**kwargs):
                return request(client(),base+"/?"+urllib.parse.urlencode({"handler":"Archive",**kwargs}))
            status,body,_=archive(federation="ALO",gender="F",division=1)
            assert status==200, (status,body[:800],log.read_text(errors="replace")[-3500:])
            assert f'data-archive-matches="{count}"' in body
            for tid,pts,pj in actual:
                assert f'data-archive-club="{html.escape(tid,quote=True)}" data-points="{pts}" data-played="{pj}"' in body
            status,club_body,_=archive(federation="ALO",gender="F",division=1,club=actual[0][0],rival=actual[1][0])
            assert status==200 and 'data-archive-player=' in club_body and "Enfrentamientos directos" in club_body, (status,club_body[:800])
            assert "12" in archive(federation="ALO",gender="F",**{"from":2000,"to":2026})[1]
            assert 'data-archive-club=' not in archive(federation="ALO",gender="M")[1]
            if os.environ.get("PFS_BROWSER_TEST")=="true":
                fixture=folder/"archive-rendered.html";fixture.write_text(club_body,encoding="utf-8")
                subprocess.run(["python3",str(ROOT/"tests/mobile-layout-smoke.py"),str(fixture),str(ROOT/"src/Web/wwwroot/style.css"),"archive"],check=True)
            # Club profile and career tabs, on the same genuinely simulated season.
            with closing(sqlite3.connect(db)) as con:
                pid,tid=con.execute("SELECT Id,TeamId FROM Players WHERE CourseId=? ORDER BY Id LIMIT 1",(cid,)).fetchone()
                group=con.execute("SELECT [Group] FROM Standings WHERE CourseId=? AND TeamId=?",(cid,tid)).fetchone()[0]
            def profile(path,**kwargs):
                status,result,_=request(client(),base+path+"?"+urllib.parse.urlencode({"course":cid,**kwargs}))
                assert status==200,(path,kwargs,status,result[:800],log.read_text(errors="replace")[-3500:])
                return result
            club_profile=profile("/ClubHistory",club=tid)
            assert 'data-club-profile=' in club_profile and "Palmar" in club_profile and "Trayectoria en la pir" in club_profile
            squad=profile("/ClubHistory",club=tid,view="squad")
            assert f'data-profile-player="{html.escape(pid,quote=True)}"' in squad
            finance=profile("/ClubHistory",club=tid,view="finance")
            assert 'data-profile-finance="2026"' in finance
            assert "Participaciones FIFP" in profile("/ClubHistory",club=tid,view="international")
            career=profile("/Career",player=pid)
            assert 'data-career-player=' in career and "Palmar" in career
            assert "Movimientos registrados" in profile("/Career",player=pid,view="market")
            assert "Participaciones y t" in profile("/Career",player=pid,view="international")
            awards=profile("/Statistics",division=1,group=group)
            assert 'data-best-xi="11"' in awards and "Bota de Oro" in awards
            if os.environ.get("PFS_BROWSER_TEST")=="true":
                for label,rendered in (("club-profile",squad),("player-profile",career),("best-xi",awards)):
                    fixture=folder/(label+"-rendered.html");fixture.write_text(rendered,encoding="utf-8")
                    subprocess.run(["python3",str(ROOT/"tests/mobile-layout-smoke.py"),str(fixture),str(ROOT/"src/Web/wwwroot/style.css"),"profile"],check=True)
            # A small synthetic FIFP payload exercises the summary projection, without seeding nine leagues.
            eid=str(uuid.uuid4()).upper()
            import base64,gzip
            with closing(sqlite3.connect(db)) as con:
                first,last,birth=con.execute("SELECT FirstName,LastName,BirthYear FROM Players WHERE CourseId=? AND Id=?",(cid,pid)).fetchone()
                home,away,hg,ag,raw=con.execute("SELECT HomeId,AwayId,HomeGoals,AwayGoals,ReportJson FROM Fixtures WHERE CourseId=? AND (HomeId=? OR AwayId=?) AND ReportJson IS NOT NULL LIMIT 1",(cid,tid,tid)).fetchone()
            if raw.startswith("pfs:gzip:v1:"): raw=gzip.decompress(base64.b64decode(raw[len("pfs:gzip:v1:"):])).decode()
            squad=[{"Id":pid,"FirstName":first,"LastName":last,"BirthYear":birth}]
            entrants=[{"Id":x,"Name":name,"Region":region,"Squad":squad if x==tid else []} for x,name,region in ((home,"Alola","ALO"),(away,"Johto","JHT"))]
            payload={"Tournaments":{"WC":{"Key":"WC","Entrants":entrants,"Champion":tid,"Matches":[{"HomeId":home,"AwayId":away,"HomeGoals":hg,"AwayGoals":ag,"Report":json.loads(raw),"Stage":"Final"}]}},"Coefficients":{"ALO":6.5},"Contribution":{"ALO":2.5}}
            with closing(sqlite3.connect(db)) as con:
                con.execute("INSERT INTO FifpEditions(Id,Kind,Gender,Year,Seed,Payload) VALUES(?,?,?,?,?,?)",(eid,"worldcup",1,2027,2026,json.dumps(payload)))
                con.commit()
            status,world,_=archive(scope="international",kind="worldcup",gender="F")
            assert status==200 and "data-archive-matches=\"1\"" in world and "Alola" in world and "Johto" in world and "Coeficiente" in world, (status,world[:800],log.read_text(errors="replace")[-3500:])
            assert 'data-career-international="WC"' in profile("/Career",player=pid,view="international")
            cid2=str(uuid.uuid4()).upper()
            payload["Tournaments"]["CL"]=payload["Tournaments"].pop("WC")
            payload["Tournaments"]["CL"]["Key"]="CL"
            # Use the recorded region of our tested club, not the synthetic WC opponent's region.
            for entrant in entrants:
                entrant["Region"]="ALO" if entrant["Id"]==tid else "JHT"
            with closing(sqlite3.connect(db)) as con:
                con.execute("INSERT INTO FifpEditions(Id,Kind,Gender,Year,Seed,Payload) VALUES(?,?,?,?,?,?)",(cid2,"clubs",1,2027,2026,json.dumps(payload)))
                con.commit()
            assert 'data-club-international="CL"' in profile("/ClubHistory",club=tid,view="international")
            # The synthetic archive above has deliberately incomplete coefficient
            # metadata. Prepare complete navigation fixtures without inventing real editions.
            payload["Gender"]=1;payload["Year"]=2027;payload["Kind"]="clubs"
            payload["Coefficients"]={};payload["Contribution"]={};payload["Slots"]={}
            payload["Tournaments"]["IL"]=json.loads(json.dumps(payload["Tournaments"]["CL"]))
            payload["Tournaments"]["IL"]["Key"]="IL"
            national=json.loads(json.dumps(payload));national["Kind"]="worldcup";national["Year"]=2025
            national["Tournaments"]={"WC":national["Tournaments"]["CL"]};national["Tournaments"]["WC"]["Key"]="WC"
            nl=json.loads(json.dumps(national));nl["Kind"]="nations";nl["Year"]=2027
            nl["Tournaments"]={"NL":nl["Tournaments"]["WC"]};nl["Tournaments"]["NL"]["Key"]="NL"
            nid=str(uuid.uuid4()).upper()
            with closing(sqlite3.connect(db)) as con:
                con.execute("UPDATE FifpEditions SET Payload=? WHERE Id=?",(json.dumps(payload),cid2))
                con.execute("UPDATE FifpEditions SET Payload=?, Year=2025 WHERE Id=?",(json.dumps(national),eid))
                con.execute("INSERT INTO FifpEditions(Id,Kind,Gender,Year,Seed,Payload) VALUES(?,?,?,?,?,?)",(nid,"nations",1,2027,2026,json.dumps(nl)))
                con.commit()
            def fifp(**kwargs):
                status,page,_=request(client(),base+"/Fifp?"+urllib.parse.urlencode(kwargs))
                assert status==200,(status,log.read_text(errors="replace")[-3500:])
                return html.unescape(page)
            wc=fifp(scope="national",gender="F",tournament="WC",year=2025)
            assert all(f'name="{name}"' in wc for name in ("scope","gender","tournament","year"))
            assert "Mundial · 2025 · Femenina" in wc and 'name="id" onchange' not in wc
            assert "Liga de Naciones · 2027 · Femenina" in fifp(id=nid,tournament="NL")
            assert "International League" in fifp(scope="clubs",gender="F",tournament="IL",year=2027)
            assert "no consta en la edición 2027" in fifp(scope="clubs",gender="F",tournament="SC",year=2027)
            assert "No hay ediciones archivadas" in fifp(scope="national",gender="M",tournament="WC",year=2025)
            # Three national groups with one bye per round; the best runner-up
            # qualifies through the actual semifinals, not the group ranking alone.
            groups={g:[g+str(i) for i in range(1,4)] for g in "ABC"}
            teams=[{"Id":x,"Name":"Selección "+x,"Region":"ALO","Squad":[]} for ids in groups.values() for x in ids]
            games=[]
            for g,ids in groups.items():
                a,b,c=ids
                for day,h,v,hg,ag in [(1,a,b,2,0),(2,b,c,1,0),(3,c,a,0,1)]:
                    games.append({"Number":len(games)+1,"HomeId":h,"AwayId":v,"HomeGoals":hg,"AwayGoals":ag,"Stage":"Grupos","Group":g,"Date":f"2025-06-{day+9:02d}"})
            for h,v in [("A1","B1"),("C1","B2")]:
                games.append({"Number":len(games)+1,"HomeId":h,"AwayId":v,"HomeGoals":1,"AwayGoals":0,"Stage":"Semifinal","Date":"2025-06-25"})
            national["Tournaments"]["WC"]={"Key":"WC","Entrants":teams,"Groups":groups,"Matches":games,"Champion":"A1"}
            with closing(sqlite3.connect(db)) as con:
                con.execute("UPDATE FifpEditions SET Payload=? WHERE Id=?",(json.dumps(national),eid))
                con.commit()
            earlier=fifp(id=eid,tournament="WC",group="A",day=1)
            last=fifp(id=eid,tournament="WC",group="B")
            assert 'name="day"' in earlier and 'Mejores segundos' in earlier
            assert 'data-team="A1" data-played="1" data-points="3" data-qualified=""' in earlier
            assert 'data-team="A3" data-played="0" data-points="0" data-qualified=""' in earlier
            assert 'data-qualified="true"' not in earlier and 'Campeón: Selección A1' not in earlier
            assert 'data-team="B2" data-played="2" data-points="3" data-qualified="true"' in last
            assert 'data-team="A2" data-played="2" data-points="3" data-qualified="false"' in last
            assert 'data-team="B3" data-played="2" data-points="0" data-qualified="false"' in last
            assert 'day=1' in earlier
            assert 'name="day"' not in fifp(id=eid,tournament="WC",stage="Semifinal")
            wc=earlier
            if os.environ.get("PFS_BROWSER_TEST")=="true":
                fixture=folder/"fifp-filters-rendered.html";fixture.write_text(wc,encoding="utf-8")
                subprocess.run(["python3",str(ROOT/"tests/mobile-layout-smoke.py"),str(fixture),str(ROOT/"src/Web/wwwroot/style.css"),"fifp-filters"],check=True)
            with closing(sqlite3.connect(db)) as con:
                assert con.execute("SELECT COUNT(*) FROM Courses").fetchone()[0]==1
                con.execute("DELETE FROM FifpEditions WHERE Id IN (?,?,?)",(eid,cid2,nid))
                con.commit()
            _,control_page,_=request(anon,base+"/Admin/Control")
            assert request(anon,base+"/Admin/Control?handler=Maintenance",{"enabled":"true","__RequestVerificationToken":token(control_page)})[0]==302
            _,page,_=request(anon,base+"/Fifp")
            assert request(anon,base+"/Admin/Logout",{"__RequestVerificationToken":token(page)})[0]==302
            assert request(anon,base+"/Jobs")[0]==503
        finally:
            process.terminate()
            try: process.wait(timeout=15)
            except subprocess.TimeoutExpired: process.kill();process.wait()
            if process.returncode not in (0,-15,1):
                print(log.read_text(errors="replace")[-4000:])

    # Simulate a crash by injecting two stale job rows only in the disposable
    # database, while the app is stopped. No job should replay automatically.
    stale=[str(uuid.uuid4()).upper(),str(uuid.uuid4()).upper()]
    with closing(sqlite3.connect(db)) as con:
        for identifier, state in zip(stale,("running","queued")):
            con.execute("""INSERT INTO SimulationJobs(Id,Kind,Status,Config,Phase,Done,Total,Log,CreatedUtc,CancelRequested)
                SELECT ?,Kind,?,Config,Phase,Done,Total,Log,CreatedUtc,0 FROM SimulationJobs WHERE Id=?""",(identifier,state,job[0]))
        con.commit()
    with (folder/"restart.log").open("w") as output:
        server=subprocess.Popen(["dotnet",str(DLL)],env=env,stdout=output,stderr=subprocess.STDOUT)
        try:
            wait_ready(server,base)
            assert request(client(),base+"/Fifp")[0]==503
            operator=client()
            _,page,_=request(operator,base+"/Admin/Login")
            assert request(operator,base+"/Admin/Login",{"UserName":"smoke","Password":password,"__RequestVerificationToken":token(page)})[0]==302
            with closing(sqlite3.connect(db)) as con:
                assert [con.execute("SELECT Status FROM SimulationJobs WHERE Id=?",(i,)).fetchone()[0] for i in stale]==["interrupted","interrupted"]
                assert con.execute("SELECT count(*) FROM Courses").fetchone()[0]==1
            _,page,_=request(operator,base+"/Admin/Control")
            assert request(operator,base+"/Admin/Control?handler=Maintenance",{"enabled":"false","__RequestVerificationToken":token(page)})[0]==302
            assert request(client(),base+"/Fifp")[0]==200
            _,page,_=request(operator,base+"/Jobs?id="+stale[0])
            assert "Repetir laboratorio" in page
            assert request(operator,base+"/Jobs?handler=Retry",{"id":stale[0]})[0]==400
            # Worker might briefly hold its polling gate: retry only if no new job was inserted.
            for _ in range(20):
                status,_,headers=request(operator,base+"/Jobs?handler=Retry",{"id":stale[0],"__RequestVerificationToken":token(page)})
                assert status==302
                with closing(sqlite3.connect(db)) as con:
                    new=con.execute("SELECT Id,Status FROM SimulationJobs WHERE Id NOT IN (?,?,?)",(*stale,job[0])).fetchone()
                if new:break
                time.sleep(.2)
            assert new and new[0] not in stale
            for _ in range(120):
                with closing(sqlite3.connect(db)) as con:
                    state=con.execute("SELECT Status FROM SimulationJobs WHERE Id=?",(new[0],)).fetchone()[0]
                if state not in ("running","queued"):break
                time.sleep(.5)
            assert state=="completed",state
            with closing(sqlite3.connect(db)) as con:
                assert con.execute("SELECT Status FROM SimulationJobs WHERE Id=?",(stale[0],)).fetchone()[0]=="interrupted"
                assert con.execute("SELECT count(*) FROM Courses").fetchone()[0]==1
        finally:
            server.terminate()
            try:server.wait(timeout=15)
            except subprocess.TimeoutExpired:server.kill();server.wait()

    # Model the tunnel boundary on loopback without requiring a Cloudflare
    # account. Real requests must still be verified on the deployed tunnel.
    tunnel_base=f"http://127.0.0.1:{port()}"
    tunnel_env=dict(env,ASPNETCORE_URLS=tunnel_base,ASPNETCORE_ENVIRONMENT="Production",DOTNET_ENVIRONMENT="Production",
        Site__AllowInsecureLoopback="false",Site__TrustedProxy="127.0.0.1",Site__CloudflareTunnel="true",
        Site__PublicHost="football.example.test",PublicLab__Enabled="false",Backups__Enabled="false")
    with (folder/"tunnel.log").open("w") as tunnel_log:
        server=subprocess.Popen(["dotnet",str(DLL)],env=tunnel_env,stdout=tunnel_log,stderr=subprocess.STDOUT)
        try:
            wait_ready(server,tunnel_base)
            assert request(client(),tunnel_base+"/Fifp")[0]==403
            head={"Host":"football.example.test","CF-Connecting-IP":"203.0.113.10","X-Forwarded-Proto":"https"}
            assert request(client(),tunnel_base+"/Fifp",headers=head)[0]==200
            assert request(client(),tunnel_base+"/Lab",headers=head)[0]==404
            assert request(client(),tunnel_base+"/Fifp",headers=dict(head,Host="other.example.test"))[0]==403
            assert request(client(),tunnel_base+"/Fifp",headers={**head,"X-Forwarded-Proto":"http"})[0]==403
            assert request(client(),tunnel_base+"/Fifp",headers={**head,"CF-Connecting-IP":"invalid"})[0]==403
        finally:
            server.terminate()
            try:server.wait(timeout=15)
            except subprocess.TimeoutExpired:server.kill();server.wait()

# Report success only after the subprocess and temporary database files are closed.
print("OK: público, autorización, CSRF, login, logout, mutación protegida, backup, bloqueo, rendimiento del laboratorio, laboratorio público aislado, backup automático, retención, centro de control, descarga privada, mantenimiento persistente, recuperación explícita y limpieza temporal.")
