from ui_theme import themed_page
from table_status import internationals,marker
"""API aislada para Alola: no utiliza el cierre de pirámides convencional."""
from alola import *
from match_center import detail as match_center_detail, league_categories, category_fields, stage, penalty_data
from kanto_api import REGIONAL_WRITE_LOCK
from fastapi import APIRouter,HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel,Field
from sqlalchemy import func

class YearRequest(BaseModel):
    year:int=Field(default=2025,ge=1900,le=9998)

def router_alola(engine):
    r=APIRouter()
    def db():return get_session(engine)
    def write(fn,year):
        if not REGIONAL_WRITE_LOCK.acquire(blocking=False):raise HTTPException(409,"Hay una operación en curso")
        try:
            with db() as session:return fn(session,year)
        except ValueError as e:raise HTTPException(400,str(e))
        finally:REGIONAL_WRITE_LOCK.release()
    def m_json(m,categories):
        return {**category_fields(m,categories),"stage":stage(m),"id":m.id,"home":m.home_team.name,"away":m.away_team.name,"home_id":m.home_team_id,"away_id":m.away_team_id,"home_score":m.home_score,
        "away_score":m.away_score,"round":m.round.value,"matchday":m.matchday,"date":m.scheduled_at.isoformat(),"status":m.status.value,"notes":m.notes,"penalties":penalty_data(m),"winner":winner(m).name if winner(m) else None}
    @r.get("/alola",response_class=HTMLResponse)
    def page():return themed_page(Path(__file__).with_name("alola.html").read_text(encoding="utf8"),"ALO")
    @r.get("/api/alola/status")
    def status():
        with db() as s:
            seeded=s.query(Country).filter_by(code="ALO").first() is not None
            years=s.query(Season.name).join(Competition).filter(Competition.country.has(code="ALO")).distinct().all()
            return {"seeded":seeded,"years":sorted(int(y[0]) for y in years),"teams":s.query(Team).filter(Team.country.has(code="ALO"),Team.is_active.is_(True)).count()}
    @r.post("/api/alola/seed")
    def seed(req:YearRequest):return write(seed_alola,req.year)
    @r.post("/api/alola/simulate")
    def simulate(req:YearRequest):
        def run(s,y):simulate_alola(s,y);return {"finished":True}
        return write(run,req.year)
    @r.post("/api/alola/resolve")
    def resolve(req:YearRequest):return write(close_alola,req.year)
    @r.get("/api/alola/season/{year}")
    def season(year:int):
        with db() as s:
            ss=alola_seasons(s,year)
            if not ss:raise HTTPException(404,"Temporada inexistente")
            cs=[]
            qualifications={g:internationals(s,"ALO",g,year) for g in ("M","F")}
            for key,v in ss.items():
                table=[]
                if v.competition.type==CompetitionType.LEAGUE:
                    table=[{"position":i+1,"id":st.team_id,"name":st.team.name,"city":st.team.city,"played":st.played,"won":st.won,"drawn":st.drawn,"lost":st.lost,"gf":st.goals_for,"ga":st.goals_against,"gd":st.goal_diff,"points":st.points} for i,st in enumerate(standings_groups(s,v)[1])]
                qualified,mode=qualifications[v.competition.gender]
                championship=ss.get("championship")
                national_ids={ts.team_id for ts in league_members(s,championship)} if championship else set()
                for row in table:
                    row["statuses"]=[]
                    if row["position"]==1 and (v.is_finished or row["played"]):
                        row["statuses"].append(marker("champion",("Campeón insular" if key.startswith("league:") else "Campeón") if v.is_finished else "Líder",not v.is_finished))
                    if row["id"] in national_ids and key.startswith("league:"):
                        row["statuses"].append(marker("playoff","Campeonato absoluto"))
                    if row["id"] in qualified:row["statuses"].append(qualified[row["id"]])
                categories=league_categories(s,v)
                matches=[m_json(m,categories) for m in sorted(v.matches,key=lambda m:(m.scheduled_at,m.id))]
                champ=table[0]["name"] if table and v.is_finished else finalists(s,v)[0].name if v.is_finished else None
                goals=s.query(Player,Team.name,func.count(MatchEvent.id)).join(MatchEvent,MatchEvent.player_id==Player.id).join(Match,Match.id==MatchEvent.match_id).join(Team,Team.id==MatchEvent.team_id).filter(Match.season_id==v.id,MatchEvent.type.in_([EventType.GOAL,EventType.PENALTY])).group_by(Player.id,Team.name).order_by(func.count(MatchEvent.id).desc(),Player.id).limit(30).all()
                scorers=[{"name":p.full_name,"team":name,"goals":n} for p,name,n in goals]
                cs.append({"key":key,"name":v.competition.name,"type":v.competition.type.value,"gender":v.competition.gender,
                    "finished":v.is_finished,"champion":champ,"classification":{"international":mode,"edition":year+1,"finished":v.is_finished,"closed":False,"no_movement":True},"table":table,"scorers":scorers,"participants":[{"id":t.team_id,"name":t.team.name,"statuses":[qualified[t.team_id]] if t.team_id in qualified else []} for t in league_members(s,v)],"matches":matches})
            return {"year":year,"finished":all(v.is_finished for v in ss.values()),"competitions":cs,"inaugural_extra_association":ISLANDS[year%3] if not alola_seasons(s,year-1) else None}
    @r.get("/api/alola/team/{tid}")
    def team(tid:int):
        with db() as s:
            t=s.query(Team).filter(Team.id==tid,Team.country.has(code="ALO")).first()
            if not t:raise HTTPException(404,"Equipo inexistente")
            row=next((r for r in catalogue() if r["team_id"]==t.catalog_key),{})
            return {"name":t.name,"city":t.city,"island":row.get("island",t.territory),"association":t.territory,"gender":t.gender,"club":t.club.name,"history":row.get("history"),"stadium":t.stadium,
              "attack":round(t.attack,1),"defense":round(t.defense,1),"players":[{"name":p.full_name,"position":p.position,"number":p.dorsal,"overall":round(p.overall,1)} for p in sorted((p for p in t.players if p.is_active),key=lambda p:p.dorsal or 0)]}
    @r.get("/api/alola/match/{mid}")
    def match(mid:int):
        with db() as s:
            m=s.query(Match).join(Season).join(Competition).filter(Match.id==mid,Competition.country.has(code="ALO")).first()
            if not m:raise HTTPException(404,"Partido inexistente")
            return match_center_detail(m,s)
    return r
