"""API compartida de federaciones, con aislamiento regional."""
from threading import Lock
from pathlib import Path
from typing import Literal
from fastapi import APIRouter,HTTPException,BackgroundTasks
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from sqlalchemy import func
from kanto import *
from models import *
from simulator import LeagueRunner
from ui_theme import themed_page
from table_status import annotate
from match_center import detail as match_center_detail, playoff_report, stage as match_stage, league_categories, category_fields, penalty_data

Gender=Literal["M","F"]
class Request(BaseModel):
    year:int=2025
    gender:Gender="M"
    division:int|None=None
    puntaneva_side:Literal["W","E"]|None=None

REGIONAL_WRITE_LOCK=Lock()

def create_router(engine,region="KNT"):
    config=REGIONS[region];SIZES=config.sizes;prefix=f"/api/{config.slug}"
    router=APIRouter();lock=REGIONAL_WRITE_LOCK;state={"running":False,"log":[]}
    def db():return get_session(engine)
    def guard():
        if not lock.acquire(blocking=False):raise HTTPException(409,"Hay una operación en curso")
    def release():lock.release()
    def checked(session,year,g,d):
        s=seasons(session,year,g,region).get(d)
        if not s:raise HTTPException(404,"Temporada no encontrada")
        return s
    def serialize_match(m,categories=None):
        return {**(category_fields(m,categories) if categories is not None else {}),"id":m.id,"home":m.home_team.name,"away":m.away_team.name,"home_id":m.home_team_id,"away_id":m.away_team_id,
                "home_score":m.home_score,"away_score":m.away_score,"matchday":m.matchday,"status":m.status.value,"round":m.round.value if m.round else None,
                "notes":m.notes,"date":m.scheduled_at.isoformat() if m.scheduled_at else None,"winner":winner(m).name if winner(m) else None,"penalties":penalty_data(m)}
    @router.get(f"/{config.slug}",response_class=HTMLResponse)
    def page():
        html=Path(__file__).with_name("kanto.html").read_text(encoding="utf8")
        if region=="HON":
            html=html.replace("KANTONESA","HOENNESA").replace("Kantonesa","Hoennesa").replace("Kanto","Hoenn").replace("/api/kanto","/api/hoenn").replace("554","504").replace("44 femeninos","54 femeninos").replace(">44<",">54<")
            html=html.replace('id="reserves">12','id="reserves">14')
        if region=="SIN":
            html=html.replace("KANTONESA","SINNOHANA").replace("Kantonesa","Sinnohana").replace("Kanto","Sinnoh").replace("/api/kanto","/api/sinnoh").replace("554","786").replace("44 femeninos","78 femeninos").replace(">44<",">78<")
            html=html.replace('id="reserves">12','id="reserves">15')
        if region=="TES":
            html=html.replace("KANTONESA","TESELIANA").replace("Kantonesa","Teseliana").replace("Kanto","Teselia").replace("/api/kanto","/api/teselia").replace("554","880").replace("44 femeninos","660 femeninos").replace(">44<",">660<")
            html=html.replace('id="reserves">12','id="reserves">56').replace("Filiales masculinos","Filiales (ambas ramas)")
        if region=="KAL":
            html=html.replace("KANTONESA","DE KALOS").replace("Kantonesa","de Kalos").replace("Kanto","Kalos").replace("/api/kanto","/api/kalos").replace("554","594").replace("44 femeninos","114 femeninos").replace(">44<",">114<")
            html=html.replace('id="reserves">12','id="reserves">22').replace("Filiales masculinos","Filiales (ambas ramas)")
            html=html.replace('<button data-view="supercup">','<button data-view="territorial">Copas territoriales</button><button data-view="supercup">')
            html=html.replace("Simular temporada y Copa","Simular temporada y copas")
        if region=="GAL":
            html=html.replace("KANTONESA","DE GALAR").replace("Kantonesa","de Galar").replace("Kanto","Galar").replace("/api/kanto","/api/galar").replace("554","1208").replace("44 femeninos","384 femeninos").replace(">44<",">384<").replace('id="reserves">12','id="reserves">0').replace("Filiales masculinos","Filiales")
            html=html.replace('<button data-view="supercup">','<button data-view="territorial">Otras copas</button><button data-view="supercup">').replace("Simular temporada y Copa","Simular temporada y copas")
        if region=="PAL":
            html=html.replace("KANTONESA","PALDEANA").replace("Kantonesa","Paldeana").replace("Kanto","Paldea").replace("/api/kanto","/api/paldea").replace("554","494").replace("44 femeninos","198 femeninos").replace(">44<",">198<").replace('id="reserves">12','id="reserves">25').replace("Filiales masculinos","Filiales (ambas ramas)")
            html=html.replace('<button data-view="supercup">','<button data-view="territorial">Copa Federación</button><button data-view="supercup">').replace("Simular temporada y Copa","Simular temporada y copas")
        return themed_page(html,region)
    @router.get(prefix+"/status")
    def status():
        with db() as session:
            country=session.query(Country).filter_by(code=region).first()
            options={}
            for g in SIZES:
                years=session.query(Season.name).join(Competition).filter(Competition.country.has(code=region),Competition.gender==g,Competition.type==CompetitionType.LEAGUE).distinct().all()
                options[g]={"years":sorted(int(y[0]) for y in years),"divisions":list(SIZES[g]),"sizes":SIZES[g],"group_sizes":{}}
                if region=="PAL":
                    from paldea import LEAGUE_NAMES,group_names
                    options[g]["division_names"]={d:LEAGUE_NAMES[g][d-1] for d in SIZES[g]}
                    options[g]["group_names"]={d:group_names(n) for d,(n,cap) in SIZES[g].items()}
                if region=="GAL":
                    from galar import LEAGUE_NAMES,group_names
                    options[g]["division_names"]={d:LEAGUE_NAMES[g][d-1] for d in SIZES[g]}
                    options[g]["group_names"]={d:group_names(n) for d,(n,cap) in SIZES[g].items()}
                if region=="SIN":
                    counts=session.query(Season.name,Competition.division,TeamSeason.group_number,func.count(TeamSeason.id)).join(Competition,Season.competition_id==Competition.id).join(TeamSeason,TeamSeason.season_id==Season.id).filter(Competition.country.has(code=region),Competition.gender==g,Competition.type==CompetitionType.LEAGUE).group_by(Season.name,Competition.division,TeamSeason.group_number).all()
                    for y,d,gr,n in counts:options[g]["group_sizes"].setdefault(y,{}).setdefault(d,{})[gr]=n
            return {"seeded":country is not None,"options":options,"teams":session.query(Team).filter(Team.country.has(code=region),Team.is_active.is_(True)).count(),"reserves":session.query(Team).filter(Team.country.has(code=region),Team.is_active.is_(True),Team.parent_team_id.isnot(None)).count(),"job":state}
    @router.post(prefix+"/seed")
    def seed(req:Request):
        guard()
        try:
            with db() as session:return seed_kanto(session,req.year,region)
        except ValueError as e:raise HTTPException(400,str(e))
        finally:release()
    @router.get(prefix+"/standings/{year}/{div}")
    def standings(year:int,div:int,gender:Gender="M"):
        with db() as session:
            s=checked(session,year,gender,div)
            sides={ts.team_id:ts.side for ts in league_members(session,s)} if region=="SIN" else {}
            payload={"finished":s.is_finished,"groups":[{"group":g,"teams":[{"position":i+1,"id":st.team_id,"name":st.team.name,"city":st.team.city,
                "side":sides.get(st.team_id),"reserve":st.team.parent_team_id is not None,"played":st.played,"won":st.won,"drawn":st.drawn,"lost":st.lost,"gf":st.goals_for,"ga":st.goals_against,"gd":st.goal_diff,"points":st.points,"form":st.form or ""} for i,st in enumerate(table)]} for g,table in standings_groups(session,s).items()]}
            payload["classification"]=annotate(session,region,gender,year,div,{x["group"]:x["teams"] for x in payload["groups"]},s.is_finished)
            return payload
    @router.get(prefix+"/matches/{year}/{div}")
    def matches(year:int,div:int,gender:Gender="M",group:int=1,matchday:int=1):
        with db() as session:
            s=checked(session,year,gender,div)
            ms=session.query(Match).filter_by(season_id=s.id,matchday=matchday,notes=f"div{div}_grupo{group}").order_by(Match.id)
            return [serialize_match(m) for m in ms]
    def cup_payload(session,s):
        # IDs follow the actual draw sequence, including preliminary rounds.
        # Use an array as the canonical chronological representation in the UI.
        categories=league_categories(session,s)
        rounds=defaultdict(list);champion=None;final_id=None
        for m in session.query(Match).filter_by(season_id=s.id).order_by(Match.id):
            name=match_stage(m)
            rounds[name].append(serialize_match(m,categories))
            if m.round==MatchRound.FINAL:
                final_id=m.id
                w=winner(m)
                if w:champion=w.name
        return {"name":s.competition.name,"participants":len(league_members(session,s)),
                "finished":s.is_finished,"rounds":dict(rounds),
                "stages":[{"label":label,"matches":matches,"is_final":any(m["id"]==final_id for m in matches)} for label,matches in rounds.items()],
                "champion":champion}
    @router.get(prefix+"/cup/{year}")
    def cup(year:int,gender:Gender="M"):
        with db() as session:
            return cup_payload(session,checked(session,year,gender,"cup"))
    @router.get(prefix+"/territorial/{year}")
    def territorial(year:int,gender:Gender="M"):
        if region not in ("KAL","GAL","PAL"):raise HTTPException(404,"No hay copas adicionales")
        if region=="PAL":
            from paldea import KEY
            KEYS=(KEY,)
        elif region=="GAL":
            from galar import EXTRAS
            KEYS=EXTRAS[gender]
        else:
            from kalos import KEYS
        with db() as session:
            return [cup_payload(session,checked(session,year,gender,key)) for key in KEYS]
    @router.get(prefix+"/supercup/{year}")
    def sc(year:int,gender:Gender="M"):
        with db() as session:
            s=seasons(session,year,gender,region).get("supercopa")
            if not s:return []
            categories=league_categories(session,s)
            return [serialize_match(m,categories) for m in s.matches]
    @router.post(prefix+"/supercup")
    def sc_sim(req:Request):
        guard()
        try:
            with db() as session:
                s=supercup(session,req.year,req.gender,region);categories=league_categories(session,s);return [serialize_match(m,categories) for m in s.matches]
        except ValueError as e:raise HTTPException(400,str(e))
        finally:release()
    @router.get(prefix+"/team/{tid}")
    def team(tid:int):
        with db() as session:
            t=session.query(Team).filter(Team.id==tid,Team.country.has(code=region)).first()
            if not t:raise HTTPException(404,"Equipo inexistente")
            extra={}
            if region=="KAL":
                from kalos import city_fr,catalogue
                row=next((r for r in catalogue()["teams"] if r["team_id"]==t.catalog_key),{})
                extra={"city_fr":city_fr(t.city),"history":row.get("history"),"owner":row.get("owner"),"project":row.get("project")}
            if region=="PAL":
                from paldea import catalogue
                row=next((r for r in catalogue()["teams"] if r["team_id"]==t.catalog_key),{})
                extra={k:row.get(k) for k in ("history","project","local_recruitment")}
            if region=="GAL":
                from galar import catalogue
                row=next((r for r in catalogue()["teams"] if r["team_id"]==t.catalog_key),{})
                extra={k:row.get(k) for k in ("city_en","history","project","surface")}
            return {**extra,"name":t.name,"active":t.is_active,"city":t.city,"stadium":t.stadium,"surface":"Césped artificial" if region=="SIN" and t.city=="Puntaneva" else extra.get("surface"),"club":t.club.name,"predecessor":t.club.predecessor.name if t.club.predecessor else None,"daylight_only":region=="TES" and t.city=="Ladrillo","territory":t.territory,"parent":t.parent_team.name if t.parent_team else None,
                    "attack":round(t.attack,1),"defense":round(t.defense,1),"morale":round(t.morale,1),"players":[{"name":p.full_name,"position":p.position,"number":p.dorsal,"overall":round(p.overall,1)} for p in sorted((p for p in t.players if p.is_active),key=lambda p:p.dorsal or 0)]}
    @router.get(prefix+"/match/{mid}")
    def match(mid:int):
        with db() as session:
            m=session.query(Match).join(Season).join(Competition).filter(Match.id==mid,Competition.country.has(code=region)).first()
            if not m:raise HTTPException(404,"Partido inexistente")
            return match_center_detail(m,session)
    @router.get(prefix+"/scorers/{year}/{div}")
    def scorers(year:int,div:int,gender:Gender="M"):
        with db() as session:
            s=checked(session,year,gender,div)
            data=session.query(Player,Team.name,func.count(MatchEvent.id)).join(MatchEvent,MatchEvent.player_id==Player.id).join(Match,Match.id==MatchEvent.match_id).join(Team,Team.id==MatchEvent.team_id).filter(Match.season_id==s.id,Match.matchday.isnot(None),MatchEvent.type.in_([EventType.GOAL,EventType.PENALTY])).group_by(Player.id,Team.name).order_by(func.count(MatchEvent.id).desc()).limit(30).all()
            return [{"name":p.full_name,"team":n,"goals":g} for p,n,g in data]
    @router.post(prefix+"/simulate")
    def simulate(req:Request,bg:BackgroundTasks):
        if req.division is not None and req.division not in SIZES[req.gender]:raise HTTPException(400,"División inválida")
        guard();state.update(running=True,log=[])
        def run():
            try:
                with db() as session:
                    ss=seasons(session,req.year,req.gender,region);runner=LeagueRunner(session)
                    for d in ([req.division] if req.division else SIZES[req.gender]):
                        if d not in ss:raise ValueError("No existe la temporada")
                        state["log"].append(f"Simulando División {d}")
                        runner.simulate_season(ss[d].id,verbose=False)
                        state["log"].append(f"División {d} completada")
                    if req.division is None:
                        state["log"].append("Simulando Copa");simulate_cup(session,req.year,req.gender,region)
                    state["log"].append("Simulación completada")
            except Exception as e:state["log"].append(f"Error: {e}")
            finally:state["running"]=False;release()
        bg.add_task(run);return {"started":True}
    @router.post(prefix+"/resolve")
    def close(req:Request):
        guard()
        try:
            with db() as session:return {"movements":resolve(session,req.year,req.gender,region,req.puntaneva_side)}
        except ValueError as e:raise HTTPException(400,str(e))
        finally:release()
    @router.get(prefix+"/playoffs/{year}")
    def playoffs(year:int,gender:Gender="M"):
        with db() as session:
            ids=[s.id for d,s in seasons(session,year,gender,region).items() if isinstance(d,int)]
            return [serialize_match(m) for m in session.query(Match).filter(Match.season_id.in_(ids),Match.round==MatchRound.PLAYOFF_ROUND).order_by(Match.scheduled_at,Match.id)]
    @router.get(prefix+"/playoff-ties/{year}")
    def playoff_ties(year:int,gender:Gender="M"):
        with db() as session:return playoff_report(session,region,year,gender)
    @router.get(prefix+"/movements/{year}")
    def movements(year:int,gender:Gender="M"):
        with db() as session:
            def roster(y):
                return {ts.team_id:(d,ts.team.name) for d,s in seasons(session,y,gender,region).items() if isinstance(d,int) for ts in league_members(session,s)}
            a,b=roster(year),roster(year+1)
            if not b:return []
            moves=[{"team":name,"from":d,"to":b[i][0]} for i,(d,name) in a.items() if i in b and d!=b[i][0]]
            moves.extend({"team":name,"from":d,"to":None,"type":"dissolved"} for i,(d,name) in a.items() if i not in b)
            moves.extend({"team":name,"from":None,"to":d,"type":"admitted"} for i,(d,name) in b.items() if i not in a)
            return moves
    return router
