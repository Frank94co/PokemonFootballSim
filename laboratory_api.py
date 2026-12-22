"""Bounded public-facing lab; one job per server process, no live DB access."""
import copy, os, secrets, tempfile, time
from pathlib import Path
from threading import Event, Lock, Thread
from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field
from simulation_lab import validate, execute, csv_text
from ui_theme import themed_page

class Request(BaseModel):
    region:str="ALO"
    seasons:int=Field(ge=1,le=50,default=5)
    runs:int=Field(ge=1,le=10,default=1)
    seed:int=Field(ge=0,le=2147483637,default=2026)

class LabManager:
    def __init__(self):
        self.lock=Lock()
        self.jobs={}
    def start(self, config):
        with self.lock:
            now=time.monotonic()
            self.jobs={k:v for k,v in self.jobs.items() if v["state"]["status"]=="running" or now-v["time"]<3600}
            if any(v["state"]["status"]=="running" for v in self.jobs.values()):
                raise HTTPException(409,"Laboratorio ocupado. Inténtalo cuando termine el experimento actual.")
            while len(self.jobs)>=8:del self.jobs[min(self.jobs,key=lambda k:self.jobs[k]["time"])]
            token=secrets.token_urlsafe(32)
            job={"stop":Event(),"time":now,"state":{"status":"running","config":config,"run":1,"progress":{},"report":None}}
            self.jobs[token]=job
        def update(**kw):
            with self.lock:job["state"].update(copy.deepcopy(kw))
        def run():
            try:
                with tempfile.TemporaryDirectory(prefix="fifp-laboratory-") as root:
                    report=execute(config,root,update,job["stop"],timeout=3600,max_bytes=2*1024**3)
                update(status=report["status"],report=report)
            except Exception:
                update(status="worker_error")
            finally:
                with self.lock:job["time"]=time.monotonic()
        Thread(target=run,daemon=True,name="fifp-lab").start()
        return {"token":token}
    def get(self, token, cancel=False):
        with self.lock:
            job=self.jobs.get(token)
            if not job or (job["state"]["status"]!="running" and time.monotonic()-job["time"]>=3600):
                raise HTTPException(404,"Experimento no disponible o caducado")
            if cancel:job["stop"].set()
            state=copy.deepcopy(job["state"])
        # Never disclose worker tracebacks or filesystem paths to web visitors.
        if state["report"]:
            for r in state["report"]["runs"]:r.pop("error",None)
        return state

manager=LabManager()
def router_laboratory():
    r=APIRouter()
    @r.get("/fifp/laboratorio",response_class=HTMLResponse)
    def page():
        return HTMLResponse(themed_page(Path(__file__).with_name("laboratory.html").read_text(encoding="utf-8"),"FIFP"))
    @r.post("/api/laboratory")
    def start(req:Request):
        if os.getenv("FIFP_LAB_ENABLED","1")!="1":raise HTTPException(503,"Laboratorio deshabilitado por el administrador")
        try:config=validate(req.region,req.seasons,req.runs,req.seed,web=True)
        except ValueError as e:raise HTTPException(422,str(e))
        return manager.start(config)
    @r.get("/api/laboratory/{token}")
    def status(token:str):
        return manager.get(token)
    @r.post("/api/laboratory/{token}/cancel")
    def cancel(token:str):
        return manager.get(token,True)
    @r.get("/api/laboratory/{token}/report")
    def report(token:str,format:str="json"):
        report=manager.get(token)["report"]
        if not report:raise HTTPException(409,"Todavía no hay resultados")
        if format=="csv":
            return Response("\ufeff"+csv_text(report),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=fifp-lab-categories.csv"})
        if format!="json":raise HTTPException(400,"Formato inválido")
        import json
        return Response(json.dumps(report,ensure_ascii=False,indent=2),media_type="application/json",headers={"Content-Disposition":"attachment; filename=fifp-lab-report.json"})
    return r
