"""Reglamento temporal de Johto. No cambia calendarios ni resultados históricos."""
from collections import defaultdict
from datetime import datetime,timedelta
import re
from models import JohtoReform,Season,Competition,CompetitionType,TeamSeason,Standing,Match,MatchStatus,MatchRound,Team,FifpEdition

# index = expansions already performed; closing index 0 makes index 1.
COUNTS=((10,10,20,30,60,162),(12,12,22,30,60,156),(14,14,24,30,54,156),
        (16,16,24,30,54,152),(18,18,24,30,54,148),(20,20,24,30,54,144))
TRANSFERS=((3,1,6,2,8,2,9,3,9,3),(3,1,6,2,8,2,9,3,9,9),
           (3,1,6,2,6,2,7,3,10,6),(3,1,6,2,6,2,7,3,10,6),
           (3,1,6,2,6,2,7,3,10,6),(3,3,3,3,3,3,6,6,9,9))

def phase(s,year):
    reform=s.get(JohtoReform,1)
    return None if not reform or year<reform.start_year else min(5,year-reform.start_year)

def capacity(p,d):
    n=COUNTS[p][d-1]
    groups=(1,1,2,3,3 if p==0 else 6,9)[d-1]
    q,r=divmod(n,groups)
    return [q+(g<r) for g in range(groups)]

def format_for(p,d):
    if p is None or p==0:return (4 if d<=4 else 2,False)
    n=capacity(p,d)[0]
    if (d in (1,2) and n==12) or (d==3 and n==12):return 3,True
    if d in (3,4,5):return 4,False
    return 2,False

def is_male_league(season):
    c=season.competition
    return c.country.code=="JHT" and c.gender=="M" and c.type==CompetitionType.LEAGUE

def latest_male(s):
    ys=[int(y) for y, in s.query(Season.name).join(Competition).filter(
        Competition.country.has(code="JHT"),Competition.gender=="M",Competition.type==CompetitionType.LEAGUE).distinct() if y.isdigit()]
    return max(ys,default=None)

def earliest_start(s):
    y=latest_male(s)
    if y is None:return None
    started=s.query(Match.id).join(Season).join(Competition).filter(
        Competition.country.has(code="JHT"),Competition.gender=="M",Season.name==str(y),
        Match.status!=MatchStatus.SCHEDULED).first()
    return y+int(bool(started))

def ensure(s):
    old=s.get(JohtoReform,1)
    if old:return old
    start=earliest_start(s)
    if start is None:return None
    # New or legacy federation, always choose a course that has not begun.
    old=JohtoReform(id=1,start_year=start);s.add(old);s.commit()
    return old

def config(s,year=None):
    r=s.get(JohtoReform,1)
    return {"start_year":r.start_year if r else None,"earliest_start":earliest_start(s),
            "phase":phase(s,year) if year is not None else None,"counts":COUNTS,"transfers":TRANSFERS}

def reschedule(s,year):
    old=s.get(JohtoReform,1);minimum=earliest_start(s)
    if minimum is None:raise ValueError("Inicializa Johto primero")
    if old and minimum>old.start_year:raise ValueError("La reforma ya comenzó; no se puede reprogramar")
    if year<minimum or year>9992:raise ValueError(f"El primer curso disponible es {minimum}")
    if old:old.start_year=year
    else:s.add(JohtoReform(id=1,start_year=year))
    s.commit()
    return config(s,year)

def group_members(s,season):
    """Legacy group tags match exactly (not e.g. group 1 vs 10)."""
    byid={ts.team_id:ts for ts in season.team_seasons}
    groups=defaultdict(list)
    if byid and all(ts.group_number for ts in byid.values()):
        for ts in byid.values():groups[ts.group_number].append(ts)
    else:
        mapping={}
        for h,a,tag in s.query(Match.home_team_id,Match.away_team_id,Match.notes).filter(
            Match.season_id==season.id,Match.matchday.isnot(None)).distinct():
            m=re.fullmatch(r"div\d+_grupo(\d+)",tag or "")
            if m:
                for tid in (h,a):mapping[tid]=int(m[1])
        for tid,ts in byid.items():groups[mapping.get(tid,ts.group_number or 1)].append(ts)
    return dict(sorted(groups.items()))

def order_key(st,side=None):
    return (0 if side=="A" else 1 if side=="B" else 0,-st.points,-st.goal_diff,-st.goals_for,st.team_id)

def tables(s,season):
    standings={st.team_id:st for st in season.standings}
    return {g:sorted([standings[t.team_id] for t in ts if t.team_id in standings],key=lambda st:order_key(st,next(t.side for t in ts if t.team_id==st.team_id))) for g,ts in group_members(s,season).items()}

def split_info(s,season):
    c=season.competition
    if c.country.code=="JHT" and c.gender=="F" and c.type==CompetitionType.LEAGUE:
        return len(season.team_seasons)==12
    if not is_male_league(season):return False
    p=phase(s,int(season.name))
    return p is not None and format_for(p,season.competition.division)[1]

def ensure_split(s,season):
    """Called after regular phase; generate and persist exactly once."""
    if not split_info(s,season):return False
    q=s.query(Match).filter(Match.season_id==season.id,Match.matchday.isnot(None))
    if q.filter(Match.matchday>33).count():return False
    if not q.count() or q.filter(Match.status!=MatchStatus.FINISHED).count():return False
    from season_manager import _round_robin
    groups=group_members(s,season)
    standings=tables(s,season)
    for g,members in groups.items():
        if len(members)!=12 or len(standings[g])!=12:raise ValueError("La división escocesa necesita doce equipos por grupo")
        mapping={x.team_id:x for x in members}
        previous_home=defaultdict(int)
        for tid, in s.query(Match.home_team_id).filter(Match.season_id==season.id,Match.matchday.isnot(None)):
            previous_home[tid]+=1
        for block,rows in (("A",standings[g][:6]),("B",standings[g][6:])):
            for row in rows:mapping[row.team_id].side=block
            games=_round_robin([row.team for row in rows],season,datetime(int(season.name),1,18)+timedelta(weeks=33),f"div{season.competition.division}_grupo{g}",1)
            # 15 edges: find orientation minimizing imbalance overall.
            edges=[(m.home_team.id,m.away_team.id) for m in games]
            best=None
            for mask in range(1<<len(games)):
                homes={r.team_id:previous_home[r.team_id] for r in rows}
                for ix,(h,a) in enumerate(edges):homes[a if mask>>ix&1 else h]+=1
                cost=sum((v-19)**2 for v in homes.values())
                if best is None or cost<best[0]:best=(cost,mask)
                if cost==0:break
            for ix,m in enumerate(games):
                if best[1]>>ix&1:m.home_team,m.away_team=m.away_team,m.home_team
                m.matchday+=33
                s.add(m)
    s.flush();season.is_finished=False;s.commit()
    return True

def enforce_positions(s,season):
    female=season.competition.country.code=="JHT" and season.competition.gender=="F" and season.competition.type==CompetitionType.LEAGUE
    if not female and (not is_male_league(season) or phase(s,int(season.name)) is None):return
    if season.competition.division>2 and not any(ts.side in ("A","B") for ts in season.team_seasons):return
    # For D1/D2 historical champion and ranking use the fixed split.
    for rows in tables(s,season).values():
        for i,st in enumerate(rows,1):st.position=i
    s.flush()

def normalized(st):
    return {"id":st.team_id,"points":st.points,"gd":st.goal_diff,"gf":st.goals_for,"played":st.played,
            "position":st.position or 999,"team":st.team}

def quality(r):
    n=max(1,r["played"])
    return (-r["points"]/n,-r["gd"]/n,-r["gf"]/n,r["id"])

def plan(p,groups,decide):
    """Pure selection rules; decide(a,b,label,division,permanence,round_idx) returns winner row."""
    dest={r["id"]:d for d,gs in groups.items() for rs in gs.values() for r in rs}
    marks=defaultdict(list)
    def move(r,d,kind):
        orig=dest[r["id"]]
        if orig==d:raise ValueError("Movimiento duplicado")
        dest[r["id"]]=d
        marks[r["id"]].append((kind,"Ascenso directo" if kind=="up" else "Descenso directo"))
    def direct(rs,d,k):
        for r in rs:move(r,d,k)
    def tie(a,b,label,d,protect=False,stage=0):
        for x in (a,b):marks[x["id"]].append(("playoff_down" if protect else "playoff",label))
        return decide(a,b,label,d,protect,stage)
    from johto_catalog import promotion_allowed
    def eligible(rs,d):
        return [r for r in rs if promotion_allowed(r,d,dest)]
    def top(rs,d,n):
        choices=eligible(rs,d)
        if len(choices)<n:raise ValueError("No hay suficientes aspirantes elegibles")
        return choices[:n]
    first,second=groups[1][1],groups[2][1]
    direct(first[-(3 if p==5 else 1):],2,"down")
    second_up=eligible(second[:-(3 if p==5 else 2)],1)[:6]
    if len(second_up)<3:raise ValueError("No hay tres aspirantes elegibles a Primera")
    direct(second_up[:2],1,"up")
    playoff=second_up[2:]
    if len(playoff)==4:
        a=tie(playoff[0],playoff[3],"Semifinal de ascenso a Primera 1",2)
        b=tie(playoff[1],playoff[2],"Semifinal de ascenso a Primera 2",2)
        w=tie(*sorted([a,b],key=lambda t:second.index(t)),"Final de ascenso a Primera",2,stage=1)
    elif len(playoff)==3:
        b=tie(playoff[1],playoff[2],"Semifinal de ascenso a Primera",2)
        w=tie(playoff[0],b,"Final de ascenso a Primera",2,stage=1)
    elif len(playoff)==2:
        w=tie(*playoff,"Final de ascenso a Primera",2)
    else:
        w=playoff[0];marks[w["id"]].append(("up","Ascenso sin oposición elegible"))
    dest[w["id"]]=1
    direct(second[-(3 if p==5 else 2):],3,"down")
    third=list(groups[3].values())
    if p<5:
        direct([r for gs in third for r in top(gs[:-1],2,3)],2,"up")
        direct([gs[-1] for gs in third],4,"down")
    else:
        third_up=[top(gs[:-2],2,2) for gs in third]
        direct([gs[0] for gs in third_up],2,"up")
        w=tie(*sorted([gs[1] for gs in third_up],key=quality),"Playoff de ascenso a Segunda",3)
        dest[w["id"]]=2
        direct([gs[-1] for gs in third],4,"down")
        a,b=sorted([gs[-2] for gs in third],key=quality)
        w=tie(a,b,"Playoff de permanencia en Tercera",3,True)
        dest[(b if w["id"]==a["id"] else a)["id"]]=4
    fourth=list(groups[4].values())
    fourth_up=[top(gs[:-(2 if p==5 else 1)],3,1 if p==5 else 3 if p<2 else 2) for gs in fourth]
    direct([r for gs in fourth_up for r in gs[:1 if p==5 else 2]],3,"up")
    if p<2:direct(sorted([gs[2] for gs in fourth_up],key=quality)[:2],3,"up")
    direct([r for gs in fourth for r in gs[-(2 if p==5 else 1):]],5,"down")
    fifth=list(groups[5].values())
    if p==0:direct([r for gs in fifth for r in top(gs[:-1],4,3)],4,"up")
    else:
        fifth_up=[top(gs[:-(2 if p in (1,5) else 1)],4,1 if p==5 else 2) for gs in fifth]
        direct([gs[0] for gs in fifth_up],4,"up")
        if p<5:direct(sorted([gs[1] for gs in fifth_up],key=quality)[:3 if p==1 else 1],4,"up")
    direct([gs[-1] for gs in fifth],6,"down")
    if p in (1,5):
        # Neighbouring territorial groups face off; three losers drop.
        for i in range(0,6,2):
            a,b=sorted([fifth[i][-2],fifth[i+1][-2]],key=quality)
            w=tie(a,b,f"Playoff de permanencia en Quinta {i//2+1}",5,True)
            dest[(b if w["id"]==a["id"] else a)["id"]]=6
    sixth=list(groups[6].values())
    sixth_up=[top(gs,5,2 if 2<=p<5 else 1) for gs in sixth]
    direct([gs[0] for gs in sixth_up],5,"up")
    if 2<=p<5:direct(sorted([gs[1] for gs in sixth_up],key=quality)[:1],5,"up")
    return dest,marks
