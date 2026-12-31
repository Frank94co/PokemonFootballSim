"""Isolated beta 0.2 lifecycle test; never accesses the user's save."""
from contextlib import closing
import html
import http.cookiejar
import json
import os
from pathlib import Path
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

ROOT = Path(__file__).resolve().parents[1]
DLL = ROOT / "src/Web/bin/Debug/net10.0/Web.dll"
assert DLL.exists()

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def browser():
    return urllib.request.build_opener(NoRedirect(), urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

def request(client, path, data=None):
    req = urllib.request.Request(base+path, data=urllib.parse.urlencode(data).encode() if data is not None else None)
    try:
        response = client.open(req, timeout=45)
    except urllib.error.HTTPError as exc:
        response = exc
    with response:
        return response.status, response.read().decode(errors="replace")

def token(page):
    m = re.search(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"', page)
    assert m, page[:1000]
    return html.unescape(m.group(1))

def post(client, path, data, form="/Admin/Games"):
    status,page=request(client,form)
    assert status==200, (status,page[:500])
    return request(client,path,dict(data,__RequestVerificationToken=token(page)))

def wait_for(condition):
    for _ in range(100):
        if condition(): return
        time.sleep(.1)
    raise AssertionError("Condición no alcanzada")

def count(path):
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
        return db.execute("SELECT count(*) FROM Courses").fetchone()[0]

with tempfile.TemporaryDirectory(prefix="pfs-games-") as tmp:
    folder=Path(tmp)
    original=folder/"original.db"
    registry=folder/"original.db.games"/"games.json"
    secret=secrets.token_urlsafe(24)
    hashed=subprocess.run(["dotnet",str(DLL),"--hash-admin-password"],input=secret+"\n",text=True,capture_output=True,check=True).stdout.strip()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0));base="http://127.0.0.1:"+str(sock.getsockname()[1])
    env={k:v for k,v in os.environ.items() if not k.startswith(("Site__","ConnectionStrings__","Database__","PublicLab__","Backups__","Games__"))}
    env.update(ASPNETCORE_ENVIRONMENT="Development",DOTNET_ENVIRONMENT="Development",
               ASPNETCORE_URLS=base,Site__Mode="Public",Site__AllowInsecureLoopback="true",
               Site__AdminUser="smoke",Site__AdminPasswordHash=hashed,Site__KeysDirectory=str(folder/"keys"),
               ConnectionStrings__Football=f"Data Source={original}",Database__Provider="Sqlite",
               Backups__Enabled="true",Backups__Directory=str(folder/"automatic"),
               PublicLab__Enabled="false",Games__Enabled="true",Games__RestartOnSwitch="true")
    def manifest():
        return json.loads(registry.read_text())
    def start(log):
        p=subprocess.Popen(["dotnet",str(DLL)],env=env,stdout=log,stderr=subprocess.STDOUT)
        try:
            for _ in range(120):
                assert p.poll() is None,"Servidor detenido antes de healthz"
                try:
                    if request(browser(),"/healthz")[0]==200:return p
                except OSError:pass
                time.sleep(.25)
            raise AssertionError("No se alcanzó healthz")
        except BaseException:
            if p.poll() is None:p.kill();p.wait()
            raise
    def login():
        c=browser()
        status,page=request(c,"/Admin/Login")
        assert status==200
        assert request(c,"/Admin/Login",{"UserName":"smoke","Password":secret,"__RequestVerificationToken":token(page)})[0]==302
        return c
    def retry_action(client,handler,fields,condition):
        for _ in range(50):
            status,body=post(client,"/Admin/Games?handler="+handler,fields)
            assert status in ((200,302) if handler=="Activate" else (302,)),status
            if condition():
                if handler=="Activate":
                    assert status==200 and 'id="game-transition"' in body
                    assert 'data-target="'+fields["id"]+'"' in body
                    assert "SwitchStatus" in body and "window.location.replace" in body
                return
            time.sleep(.25)
        raise AssertionError(handler+" no completado")
    logpath=folder/"server.log"
    with logpath.open("w") as log:
        p=start(log)
        try:
            visitor=browser()
            assert request(visitor,"/Admin/Games")[0] in (302,401,403)
            assert request(visitor,"/Admin/Games?handler=SwitchStatus&target=original")[0] in (302,401,403)
            assert request(visitor,"/Admin/Games?handler=Create",{"expected":"original","name":"intruso"})[0]==403
            status,page=request(visitor,"/")
            assert status==200 and page.count('id="site-navigation"')==1
            assert 'class="active-game"' not in page and "/Admin/Games" not in page
            admin=login()
            for url in ("/","/Fifp","/Admin/Games","/Admin/Control","/Jobs"):
                status,page=request(admin,url)
                assert status==200 and page.count('id="site-navigation"')==1, (url,status)
                assert 'class="active-game"' in page and "Partida original" in page, url
            assert request(admin,"/Admin/Games?handler=Create",{"expected":"original","name":"sin csrf"})[0]==400
            status,body=request(admin,"/Admin/Games?handler=SwitchStatus&target=original")
            assert status==200 and json.loads(body)=={"activeId":"original","pendingId":None,"ready":True}
            assert count(original)==0
            wait_for(lambda: bool(list((folder/"automatic").glob("pfs-auto-*.db"))))
            for _ in range(40):
                status,_=post(admin,"/?handler=Initialize",{"region":"ALO","gender":"F","year":"2026","seed":"2026"},"/?region=ALO")
                assert status==302
                if count(original)==1:break
                time.sleep(.25)
            assert count(original)==1
            with closing(sqlite3.connect(original)) as db:
                course=db.execute("SELECT Id FROM Courses").fetchone()[0]
            for url in ("/","/Management","/Statistics","/Honours"):
                status,page=request(admin,url+"?course="+course)
                assert status==200 and page.count('id="course-navigation"')==1, (url,status)
                assert page.lower().count("course="+course.lower())>=4, url
            retry_action(admin,"Rename",{"expected":"original","id":"original","name":"Historial Alola"},lambda:manifest()["Games"][0]["Name"]=="Historial Alola")
            assert "Historial Alola" in request(admin,"/Fifp")[1]
            retry_action(admin,"Create",{"expected":"original","name":"Partida limpia"},lambda:len(manifest()["Games"])==2)
            slot=next(x["Id"] for x in manifest()["Games"] if x["Id"]!="original")
            assert request(admin,"/Admin/Games?handler=Activate",{"expected":"original","id":slot})[0]==400
            assert post(admin,"/Admin/Games?handler=Activate",{"expected":"original","id":slot,"confirmation":"NO"})[0]==400
            retry_action(admin,"Activate",{"expected":"original","id":slot,"confirmation":"CAMBIAR"},lambda:manifest()["ActiveId"]==slot)
            assert p.wait(timeout=40)==0
            p=start(log)
            admin=login()
            fresh=registry.parent/slot/"football.db"
            status,body=request(admin,"/Admin/Games?handler=SwitchStatus&target="+slot)
            assert status==200 and json.loads(body)=={"activeId":slot,"pendingId":None,"ready":True}
            assert not json.loads(request(admin,"/Admin/Games?handler=SwitchStatus&target=original")[1])["ready"]
            assert count(fresh)==0 and count(original)==1
            assert "Partida limpia" in request(admin,"/Admin/Games")[1]
            assert "Partida limpia" in request(admin,"/Fifp")[1]
            assert post(admin,"/Admin/Games?handler=Create",{"expected":"original","name":"obsoleta"})[0]==400
            wait_for(lambda:bool(list((fresh.parent/"backups"/"automatic").glob("pfs-auto-*.db"))))
            retry_action(admin,"Activate",{"expected":slot,"id":"original","confirmation":"CAMBIAR"},lambda:manifest()["ActiveId"]=="original")
            assert p.wait(timeout=40)==0
            p=start(log);admin=login()
            status,body=request(admin,"/Admin/Games?handler=SwitchStatus&target=original")
            assert status==200 and json.loads(body)=={"activeId":"original","pendingId":None,"ready":True}
            assert count(original)==1 and count(fresh)==0
            retry_action(admin,"Archive",{"expected":"original","id":slot,"archived":"true"},lambda:next(x for x in manifest()["Games"] if x["Id"]==slot)["Archived"])
            assert fresh.exists()
            retry_action(admin,"Archive",{"expected":"original","id":slot,"archived":"false"},lambda:not next(x for x in manifest()["Games"] if x["Id"]==slot)["Archived"])
            assert count(original)==1 and fresh.exists()
            print("OK: administrador, CSRF, espera sin redirección, estado real, reinicio controlado, aislamiento, backups independientes, regreso y archivo reversible.")
        except BaseException:
            log.flush()
            print(logpath.read_text(errors="replace")[-5000:])
            raise
        finally:
            if p.poll() is None:
                p.terminate()
                try:p.wait(timeout=40)
                except subprocess.TimeoutExpired:p.kill();p.wait()
