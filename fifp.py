"""Adaptador de la base regional a la FIFP. Sin mutaciones sobre equipos/partidos regionales."""
from datetime import datetime
import json
from sqlalchemy import func
from models import Country,Competition,CompetitionType,Season,Team,Player,TeamSeason,Standing,Match,MatchRound,MatchStatus,FifpEdition
from kanto import standings_groups,winner
from fifp_engine import *

def records(session,kind,g,before=None):
    q=session.query(FifpEdition).filter_by(kind=kind,gender=g)
    if before is not None:q=q.filter(FifpEdition.year<before)
    return [json.loads(r.payload) for r in q.order_by(FifpEdition.year)]
def existing(session,kind,g,year):
    r=session.query(FifpEdition).filter_by(kind=kind,gender=g,year=year).first()
    return json.loads(r.payload) if r else None
def snapshot(t):
    return {"id":t.id,"name":t.name,"region":t.country.code,"attack":round(t.attack,2),"defense":round(t.defense,2)}
def is_eligible(t,g):
    return t.gender==g and t.is_active and t.parent_team_id is None
def finals(s):
    final=[m for m in s.matches if m.round==MatchRound.FINAL and m.status==MatchStatus.FINISHED] if s else []
    if len(final)!=1:return None
    m=final[0];w=winner(m)
    if not w:return None
    return w,m.away_team if m.home_team_id==w.id else m.home_team

def sorted_groups(s,session):
    # Johto legado no asigna group_number a todos los equipos: ordenar por tabla.
    members={x.team_id for x in s.team_seasons}
    rows=[x for x in s.standings if x.team_id in members]
    if {x.team_id for x in rows}!=members or any(not x.played for x in rows):
        raise ValueError(f"{s.competition.country.name}: tabla incompleta de {s.competition.name} {s.name}")
    if s.competition.country.code=="JHT":
        from johto_reform import phase,tables
        if s.competition.gender=="F" or phase(session,int(s.name)) is not None:return tables(session,s)[1]
    return sorted(rows,key=lambda st:(-st.points/max(1,st.played),-st.goal_diff/max(1,st.played),-st.goals_for/max(1,st.played),st.team_id))

def domestic_region(session,c,g,year,provisional=False):
    # En las temporadas partido, 2025 termina junio de 2026.
    cutoff=datetime(year,7,1)
    comp=session.query(Competition).filter(Competition.country.has(code=c),Competition.gender==g).all()
    if not comp:raise ValueError(f"{REGIONS[c]}: federación no inicializada para esta rama")
    if c=="ALO":
        main=next((x for x in comp if x.short_name==("championship" if g=="M" else "women:league")),None)
        cup=next((x for x in comp if x.short_name==("cup" if g=="M" else "women:cup")),None)
    else:
        main=next((x for x in comp if x.type==CompetitionType.LEAGUE and x.division==1),None)
        cup=next((x for x in comp if x.type==CompetitionType.CUP and not (x.short_name or "").startswith("territorial:")),None)
    if not main or not cup:raise ValueError(f"{REGIONS[c]}: falta liga o copa")
    # No reutilizar una temporada vieja inadvertidamente: exigir el último curso esperado.
    name=str(year-1)
    league=session.query(Season).filter_by(competition_id=main.id,name=name).first()
    cup_season=session.query(Season).filter_by(competition_id=cup.id,name=name).first()
    if not league or (not provisional and (not league.is_finished or not league.end_date or league.end_date>=cutoff)):
        raise ValueError(f"{REGIONS[c]}: termina el campeonato {name} antes de iniciar FIFP {year}")
    pair=finals(cup_season)
    if not pair and not provisional:raise ValueError(f"{REGIONS[c]}: termina la copa {name} antes de iniciar FIFP {year}")
    if not provisional and (not cup_season.end_date or cup_season.end_date>=cutoff):raise ValueError(f"{REGIONS[c]}: la copa no termina antes del corte")
    ranked=[];seen=set()
    def add(t):
        if t.id not in seen and is_eligible(t,g):ranked.append(snapshot(t));seen.add(t.id)
    if c=="ALO" and g=="M":
        f=finals(league)
        if not f:raise ValueError("Alola: termina la final del campeonato absoluto")
        for t in f:add(t)
        semifinalists=[]
        for m in league.matches:
            if m.round==MatchRound.SEMIFINAL and m.status==MatchStatus.FINISHED:
                w=winner(m)
                if w:semifinalists.append(m.away_team if m.home_team_id==w.id else m.home_team)
        island=[]
        for cc in comp:
            if (cc.short_name or "").startswith("league:"):
                ss=session.query(Season).filter_by(competition_id=cc.id,name=name).first()
                if not ss or not ss.is_finished:raise ValueError("Alola: termina las ligas insulares")
                island.extend(sorted_groups(ss,session))
        island.sort(key=lambda st:(-st.points/max(1,st.played),-st.goal_diff/max(1,st.played),-st.goals_for/max(1,st.played),st.team_id))
        order={x.team_id:i for i,x in enumerate(island)}
        for t in sorted(semifinalists,key=lambda t:order.get(t.id,999)):add(t)
        for st in island:add(st.team)
    else:
        for st in sorted_groups(league,session):add(st.team)
    league_cap=None
    if c=="JHT" and g=="M":
        from johto_reform import phase
        p=phase(session,int(name))
        if p is not None:
            # Relegated clubs never enter via the league; cup and holders are separate.
            ranked=ranked[:len(league.team_seasons)-(1 if p<5 else 3)]
            if p<5:league_cap=int(len(league.team_seasons)*.65)
    if c=="JHT" and g=="F":
        from johto_women import league_seasons
        if 2 in league_seasons(session,int(name)):
            relegated={st.team_id for st in sorted_groups(league,session)[-2:]}
            ranked=[row for row in ranked if row["id"] not in relegated]
    champ=pair[0] if pair else None
    return {"season":name,"ranked":ranked,"league_cap":league_cap,"cup":snapshot(champ) if champ and is_eligible(champ,g) else None,
            "eligible":[snapshot(x) for x in session.query(Team).filter(Team.country.has(code=c),Team.gender==g,Team.is_active.is_(True),Team.parent_team_id.is_(None))]}

def domestic_all(session,g,year):
    result={};errors={}
    for c in REGIONS:
        try:result[c]=domestic_region(session,c,g,year)
        except ValueError as e:errors[c]=str(e)
    return result,errors

def national_teams(session,g):
    # Mejor disponible por nacionalidad, no simplemente por club. 23 y reparto 3-8-8-4.
    countries={c.code:c for c in session.query(Country).filter(Country.code.in_(REGIONS))}
    if len(countries)!=9:raise ValueError("Inicializa las nueve federaciones antes de convocar selecciones")
    pool=defaultdict(list)
    ranked=session.query(Player.id,func.row_number().over(
        partition_by=(Player.nationality,Player.position),
        order_by=(Player.overall.desc(),Player.id)).label("rn")).join(Team).filter(
        Player.is_active.is_(True),Team.is_active.is_(True),Team.gender==g,
        Player.nationality.in_([c.name for c in countries.values()]),
        Player.position.in_(["GK","DEF","MID","FWD"])).subquery()
    # Solo se materializan hasta ocho candidatos por posición y federación.
    for p in session.query(Player).join(ranked,Player.id==ranked.c.id).filter(ranked.c.rn<=8).order_by(Player.overall.desc(),Player.id):
        pool[(p.nationality,p.position)].append(p)
    teams=[]
    for rank,code in enumerate([c for league in NATIONS[g] for c in league]):
        country=countries[code];squad=[]
        for pos,n in [("GK",3),("DEF",8),("MID",8),("FWD",4)]:
            cand=pool[(country.name,pos)]
            if len(cand)<n:raise ValueError(f"{country.name}: jugadores {g} insuficientes para {pos}")
            squad.extend({"id":p.id,"name":p.full_name,"position":pos,"club":p.team.name,"overall":round(p.overall,2),"shooting":round(p.shooting,2),"defending":round(p.defending,2)} for p in cand[:n])
        for number,p in enumerate(squad,1):p["number"]=number
        starters=[p for pos,n in [("GK",1),("DEF",4),("MID",4),("FWD",2)] for p in [x for x in squad if x["position"]==pos][:n]]
        base=99-rank*4 if rank<8 else 60
        attack=sum(x["shooting"] for x in starters if x["position"] in ("MID","FWD"))/6
        defense=sum(x["defending"] for x in starters if x["position"] in ("GK","DEF"))/5
        teams.append({"id":code,"region":code,"name":country.name,"attack":round(.7*base+.3*attack,2),"defense":round(.7*base+.3*defense,2),"squad":squad})
    return teams

def run(session,kind,g,year,seed):
    if not (1900<=year<=9997):raise ValueError("Año fuera de rango")
    if kind not in ("clubs","worldcup","nations") or g not in ("M","F"):raise ValueError("Modalidad inválida")
    old=existing(session,kind,g,year)
    if old:return old
    previous=records(session,kind,g)
    interval={"clubs":1,"worldcup":4,"nations":2}[kind]
    if previous and year!=previous[-1]["year"]+interval:raise ValueError(f"La próxima edición debe ser {previous[-1]['year']+interval}")
    if kind=="clubs":
        domestic,errors=domestic_all(session,g,year)
        if errors:raise ValueError(" · ".join(errors.values()))
        value=simulate_clubs(g,year,domestic,previous,seed)
    else:
        teams=national_teams(session,g)
        rank={v["region"]:v["position"] for v in national_ranking(g,records(session,"worldcup",g,before=year)+records(session,"nations",g,before=year))}
        teams.sort(key=lambda t:rank[t["region"]])
        value=simulate_worldcup(g,year,teams,seed) if kind=="worldcup" else simulate_nations(g,year,teams,previous[-1] if previous else None,seed)
    from fifp_details import archive_details
    archive_details(session,value)
    session.add(FifpEdition(kind=kind,gender=g,year=year,payload=json.dumps(value,ensure_ascii=False,separators=(",",":"))))
    session.commit();return value

def honours(session,g):
    result={}
    for k,h in HISTORY[g].items():
        result[k]=[{"name":REGIONS.get(n,n),"titles":v,"historic":v,"simulated":0} for n,v in h.items()]
    for kind in ("clubs","worldcup","nations"):
        for p in records(session,kind,g):
            for k,t in p["tournaments"].items():
                champ=next(x for x in t["entrants"] if x["id"]==t["champion"])
                name=champ["name"];rows=result.setdefault(k,[])
                row=next((x for x in rows if x["name"]==name),None)
                if row:row["titles"]+=1;row["simulated"]+=1
                else:rows.append({"name":name,"titles":1,"historic":0,"simulated":1})
    for rows in result.values():rows.sort(key=lambda x:(-x["titles"],x["name"]))
    return result
