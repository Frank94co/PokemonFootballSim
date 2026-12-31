"""Run after dotnet build. Uses an isolated SQLite DB, not the user's save."""
from contextlib import closing
import html
import json
import http.cookiejar
import os
import pathlib
import re
import secrets
import socket
import sqlite3
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
DLL = ROOT / "src/Web/bin/Debug/net10.0/Web.dll"
assert DLL.exists(), "Ejecuta dotnet build antes de esta prueba."

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def client():
    return urllib.request.build_opener(NoRedirect(), urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

def request(browser, url, data=None):
    encoded = urllib.parse.urlencode(data).encode() if data is not None else None
    try:
        response = browser.open(url, data=encoded, timeout=30)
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

with tempfile.TemporaryDirectory(prefix="pfs-alpha10-") as tmp:
    folder = pathlib.Path(tmp)
    db = folder / "test.db"
    backup = folder / "backup.db"
    password = secrets.token_urlsafe(24)
    hashed = subprocess.run(["dotnet", str(DLL), "--hash-admin-password"], input=password+"\n",
        capture_output=True, text=True, check=True).stdout.strip()
    env = {k:v for k,v in os.environ.items() if not k.startswith(("Site__", "ConnectionStrings__", "Database__"))}
    env.update({"ASPNETCORE_ENVIRONMENT":"Development","DOTNET_ENVIRONMENT":"Development",
        "Site__Mode":"Public","Site__AllowInsecureLoopback":"true","Site__AdminUser":"smoke",
        "Site__AdminPasswordHash":hashed,"Site__KeysDirectory":str(folder/"keys"),
        "ConnectionStrings__Football":f"Data Source={db}","Database__Provider":"Sqlite"})
    p = port()
    base = f"http://127.0.0.1:{p}"
    env["ASPNETCORE_URLS"] = base
    log = folder/"server.log"
    with log.open("w") as output:
        process = subprocess.Popen(["dotnet",str(DLL)],env=env,stdout=output,stderr=subprocess.STDOUT)
        try:
            wait_ready(process,base)
            anon = client()
            status, page, _ = request(anon,base+"/?region=ALO")
            assert status==200 and "Inicializar Alola" not in page
            assert "Simular todas las regiones" not in request(anon,base+"/Fifp")[1]
            assert request(anon,base+"/Jobs")[0] in (302,401,403)
            assert request(anon,base+"/Jobs?handler=Markets")[0] in (302,401,403)
            for route in ("/?handler=Initialize","/?handler=Advance","/?handler=Simulate","/Fifp?handler=Simulate","/Jobs?handler=Global","/Jobs?handler=Lab","/Jobs?handler=Cancel"):
                assert request(anon,base+route,{})[0]==403,route
            with closing(sqlite3.connect(db)) as con:
                assert con.execute("select count(*) from Courses").fetchone()[0]==0
            _,page,_=request(anon,base+"/Admin/Login")
            csrf=token(page)
            assert request(anon,base+"/Admin/Login",{"UserName":"smoke","Password":"wrong","__RequestVerificationToken":csrf})[0]==200
            assert request(anon,base+"/Jobs")[0] in (302,401,403)
            _,page,_=request(anon,base+"/Admin/Login")
            csrf=token(page)
            status,_,headers=request(anon,base+"/Admin/Login",{"UserName":"smoke","Password":password,
                "ReturnUrl":"https://example.org/","__RequestVerificationToken":csrf})
            assert status==302 and not headers.get("Location","").startswith("https://example.org")
            assert request(anon,base+"/Jobs")[0]==200
            assert request(anon,base+"/?handler=Initialize",{"region":"ALO","gender":"F","year":"2026","seed":"2026"})[0]==400
            status,page,_=request(anon,base+"/?region=ALO")
            assert status==200 and "Inicializar Alola" in page
            status,_,_=request(anon,base+"/?handler=Initialize",{"region":"ALO","gender":"F","year":"2026","seed":"2026","__RequestVerificationToken":token(page)})
            assert status==302
            with closing(sqlite3.connect(db)) as con:
                assert con.execute("select count(*) from Courses").fetchone()[0]==1
            subprocess.run(["dotnet",str(DLL),"--backup-sqlite",str(db),str(backup)],check=True)
            with closing(sqlite3.connect(backup)) as con:
                assert con.execute("pragma quick_check").fetchone()[0]=="ok"
                assert con.execute("select count(*) from Courses").fetchone()[0]==1
            assert subprocess.run(["dotnet",str(DLL),"--backup-sqlite",str(db),str(backup)],capture_output=True).returncode!=0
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
            _,page,_=request(anon,base+"/Fifp")
            assert request(anon,base+"/Admin/Logout",{"__RequestVerificationToken":token(page)})[0]==302
            assert request(anon,base+"/Jobs")[0] in (302,401,403)
        finally:
            process.terminate()
            try: process.wait(timeout=15)
            except subprocess.TimeoutExpired: process.kill();process.wait()
            if process.returncode not in (0,-15,1):
                print(log.read_text(errors="replace")[-4000:])

# Report success only after the subprocess and temporary database files are closed.
print("OK: público, autorización, CSRF, login, logout, mutación protegida, backup, bloqueo, rendimiento del laboratorio y limpieza temporal.")
