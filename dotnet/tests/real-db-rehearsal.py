"""Optional real-save test; explicitly creates a NEW private copy, never writes the source.
Run with the Release build and enough free space. Produces local reports (do not publish DB/logs).
"""
import argparse
import json
import os
from pathlib import Path
import re
import html
import socket
import sqlite3
from contextlib import closing
import subprocess
import time
import urllib.request
import urllib.parse
import http.cookiejar

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--source",required=True,type=Path)
parser.add_argument("--output",required=True,type=Path,help="New directory for the private copy and reports")
parser.add_argument("--year",required=True,type=int,help="First unfinished domestic course")
parser.add_argument("--seed",type=int,default=2026)
parser.add_argument("--timeout-minutes",type=int,default=120)
args=parser.parse_args()
source=args.source.resolve(strict=True)
if not source.is_file():parser.error("source must be a SQLite file")
output=args.output.resolve()
if output.exists():parser.error("output must not exist")
if not 1900<=args.year<=9996 or args.timeout_minutes<1:parser.error("invalid year/timeout")
root=Path(__file__).resolve().parents[1]
dll=root/"src/Web/bin/Release/net10.0/Web.dll"
if not dll.is_file():parser.error("Run dotnet build -c Release first")
output.mkdir(mode=0o700,parents=True)
db=output/"rehearsal.db"
subprocess.run(["dotnet",str(dll),"--backup-sqlite",str(source),str(db)],check=True)
with socket.socket() as sock:
    sock.bind(("127.0.0.1",0))
    port=sock.getsockname()[1]
base=f"http://127.0.0.1:{port}"
env={k:v for k,v in os.environ.items() if not k.lower().startswith(("site__", "connectionstrings__", "database__", "publiclab__", "backups__", "aspnetcore_", "dotnet_environment"))}
env.update({"Site__Mode":"Local","ConnectionStrings__Football":f"Data Source={db}",
            "Database__Provider":"Sqlite","Backups__Enabled":"false","ASPNETCORE_URLS":base,
            "ASPNETCORE_ENVIRONMENT":"Development","DOTNET_ENVIRONMENT":"Development"})
browser=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def get(path):
    with browser.open(base+path,timeout=30) as r:return r.read()
def status(job_id):
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as con:
        con.row_factory=sqlite3.Row
        return dict(con.execute("SELECT Id,Status,Phase,Done,Total,Error FROM SimulationJobs WHERE Id=?",(job_id,)).fetchone())
with (output/"server.log").open("w",encoding="utf-8") as log:
    process=subprocess.Popen(["dotnet",str(dll)],env=env,cwd=root,stdout=log,stderr=subprocess.STDOUT)
    try:
        for _ in range(150):
            if process.poll() is not None:raise RuntimeError("Host terminated; see server.log")
            try:
                get("/healthz");break
            except OSError:time.sleep(.3)
        else:raise RuntimeError("Host did not become ready")
        page=get("/Jobs").decode()
        token=html.unescape(re.search(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"',page).group(1))
        with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as con:
            existing={r[0] for r in con.execute("SELECT Id FROM SimulationJobs")}
        job_id=None
        for _ in range(10):
            data=urllib.parse.urlencode({"year":args.year,"seed":args.seed,"__RequestVerificationToken":token}).encode()
            with browser.open(base+"/Jobs?handler=Global",data=data,timeout=60) as r:body=r.read().decode()
            with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as con:
                new=[r[0] for r in con.execute("SELECT Id FROM SimulationJobs") if r[0] not in existing]
            if len(new)==1:job_id=new[0];break
            time.sleep(.5)
        if job_id is None:raise RuntimeError("Global job not accepted; check year/preflight and server.log")
        deadline=time.monotonic()+args.timeout_minutes*60
        with (output/"samples.jsonl").open("w",encoding="utf-8") as samples:
            while True:
                if process.poll() is not None:raise RuntimeError("Host terminated; see server.log")
                state=status(job_id)
                print(f'{state["Status"]}: {state["Done"]}/{state["Total"]} {state["Phase"]}',flush=True)
                try:
                    samples.write(json.dumps(json.loads(get("/Admin/Control?handler=Diagnostics")))+"\n");samples.flush()
                except OSError:pass
                if state["Status"] not in ("queued","running"):break
                if time.monotonic()>=deadline:raise TimeoutError("Time limit reached; rehearsal copy retained")
                time.sleep(10)
        (output/"job.json").write_bytes(get("/Jobs?handler=Download&format=json&id="+job_id))
        if state["Status"]!="completed":raise RuntimeError(f'Job terminated: {state["Status"]}')
        with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as con:
            assert con.execute("PRAGMA quick_check").fetchone()[0]=="ok"
        print("OK — private rehearsal copy and diagnostic reports:",output)
    finally:
        process.terminate()
        try:process.wait(timeout=100)
        except subprocess.TimeoutExpired:process.kill();process.wait()
