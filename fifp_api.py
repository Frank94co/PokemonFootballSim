from ui_theme import themed_page
"""Interfaz REST de la FIFP."""
from pathlib import Path
from typing import Literal
from fastapi import APIRouter,HTTPException,BackgroundTasks
from fastapi.responses import HTMLResponse
from pydantic import BaseModel,Field
from models import get_session
from kanto_api import REGIONAL_WRITE_LOCK
from fifp import *
from global_simulation import GlobalJob, suggest_year

Gender=Literal["M","F"]
Kind=Literal["clubs","worldcup","nations"]
class Request(BaseModel):
    kind:Kind="clubs"
    gender:Gender="M"
    year:int=Field(2026,ge=1900,le=9997)
    seed:int=Field(2026,ge=0,le=2147483647)

class GlobalRequest(BaseModel):
    year:int=Field(2025,ge=1900,le=9995)
    seed:int=Field(2026,ge=0,le=2147483647)

def router_fifp(engine, johto=None):
    r=APIRouter()
    job=GlobalJob(engine,johto,REGIONAL_WRITE_LOCK)
    @r.get("/api/fifp/global/status")
    def global_status():return job.snapshot()
    @r.get("/api/fifp/global/year")
    def global_year():return {"year":suggest_year(engine)}
    @r.post("/api/fifp/global/simulate")
    def global_simulate(req:GlobalRequest,bg:BackgroundTasks):
        try:return job.start(req.year,req.seed,bg)
        except ValueError as e:raise HTTPException(409 if "operación en curso" in str(e) else 400,str(e))

    @r.get("/fifp",response_class=HTMLResponse)
    def page():return HTMLResponse(themed_page(Path(__file__).with_name("fifp.html").read_text(encoding="utf8"),"FIFP"))
    @r.get("/api/fifp/status")
    def status(gender:Gender="M",year:int=2026):
        with get_session(engine) as s:
            result,errors=domestic_all(s,gender,year)
            ps=records(s,"clubs",gender,before=year);coeff=coefficients(gender,year,ps)
            archived=existing(s,"clubs",gender,year)
            slots=archived["slots"] if archived else slot_table(gender,coeff)
            if not archived and not errors:
                try:coeff,slots,_=qualification_slots(gender,year,result,ps)
                except ValueError as e:errors["JHT"]=str(e)
            return {"ready":not errors,"regions":{c:{"name":name,"ready":c in result,"reason":errors.get(c),"season":result[c]["season"] if c in result else None} for c,name in REGIONS.items()},"coefficients":coeff,"slots":slots,
                    "editions":{k:[p["year"] for p in records(s,k,gender)] for k in ("clubs","worldcup","nations")}}
    @r.get("/api/fifp/editions")
    def editions(gender:Gender="M"):
        with get_session(engine) as s:
            return {k:[{"year":p["year"],"champions":{key:next(x["name"] for x in t["entrants"] if x["id"]==t["champion"]) for key,t in p["tournaments"].items()}} for p in records(s,k,gender)] for k in ("clubs","worldcup","nations")}
    @r.get("/api/fifp/edition/{kind}/{year}")
    def get_edition(kind:Kind,year:int,gender:Gender="M"):
        with get_session(engine) as s:
            p=existing(s,kind,gender,year)
            if p is None:raise HTTPException(404,"Edición aún no disputada")
            return p
    @r.post("/api/fifp/simulate")
    def simulate(req:Request):
        if not REGIONAL_WRITE_LOCK.acquire(blocking=False):raise HTTPException(409,"Hay otra operación en curso")
        try:
            with get_session(engine) as s:
                try:return run(s,req.kind,req.gender,req.year,req.seed)
                except ValueError as e:s.rollback();raise HTTPException(400,str(e))
        finally:REGIONAL_WRITE_LOCK.release()
    @r.get("/api/fifp/ranking")
    def ranking(gender:Gender="M"):
        with get_session(engine) as s:return national_ranking(gender,records(s,"worldcup",gender)+records(s,"nations",gender))
    @r.get("/api/fifp/honours")
    def palmares(gender:Gender="M"):
        with get_session(engine) as s:return honours(s,gender)
    @r.get("/api/fifp/squads")
    def squads(gender:Gender="M"):
        with get_session(engine) as s:
            try:return national_teams(s,gender)
            except ValueError as e:raise HTTPException(400,str(e))
    return r
