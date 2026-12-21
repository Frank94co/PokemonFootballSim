"""Sinnoh-specific territorial quotas, last-tier flexibility, and four-team Supercup."""
from kanto import *
from fractions import Fraction

def quality(st):
    n=max(1,st.played or 0)
    return (-Fraction(st.points or 0,n),-Fraction(st.goal_diff or 0,n),-Fraction(st.goals_for or 0,n),st.team_id)

def group_side(g,ng):return "W" if g<=ng//2 else "E"

def assign_sinnoh(teams,side,gender,d,previous):
    ng,cap=SINNOH.sizes[gender][d]
    if ng==1:return {1:teams}
    result={}
    for v in ("W","E"):
        members=[t for t in teams if side[t.id]==v]
        gs=[g for g in range(1,ng+1) if group_side(g,ng)==v]
        q,r=divmod(len(members),len(gs))
        if d!=max(SINNOH.sizes[gender]) and (q!=cap or r):raise ValueError(f"División {d}: cupos inconsistentes en {v}")
        if q<2:raise ValueError(f"División {d}: no quedan equipos suficientes en {v}")
        caps={g:q+(i<r) for i,g in enumerate(gs)}
        result.update({g:[] for g in gs})
        def preferred(t):
            i=SINNOH.territories.index(t.territory)
            if t.city=="Puntaneva" and v=="E":i=5 # northern eastern group, provisional
            if ng<8:p=[i*ng//8+1]
            else:p=list(range(i*ng//8+1,(i+1)*ng//8+1))
            return [g for g in p if g in gs] or gs
        for t in sorted(members,key=lambda t:(len(preferred(t)),t.id)):
            p=preferred(t);old=previous.get(t.id)
            if old in p:p=[old]+[g for g in p if g!=old]
            fallback=sorted(gs,key=lambda g:(min(abs(g-h) for h in p),len(result[g]),g))
            g=next(g for g in p+fallback if len(result[g])<caps[g])
            result[g].append(t)
    return dict(sorted(result.items()))

def resolve_sinnoh(session,year,gender,puntaneva_side=None):
    sizes=SINNOH.sizes[gender];ss=seasons(session,year,gender,"SIN");cs=competitions(session,gender,"SIN")
    if any(isinstance(k,int) or k=="cup" for k in seasons(session,year+1,gender,"SIN")):raise ValueError("La próxima temporada ya existe")
    if any(d not in ss or not ss[d].is_finished for d in sizes) or not ss.get("cup") or not ss["cup"].is_finished:raise ValueError("Termina todas las ligas y la Copa antes del cierre")
    # Both branches use one seasonal city assignment. If the other branch already closed,
    # respect its stored assignment; a contradictory request is rejected.
    other=seasons(session,year+1,"F" if gender=="M" else "M","SIN")
    known=next((ts.side for d,s in other.items() if isinstance(d,int) for ts in league_members(session,s) if ts.team.city=="Puntaneva"),None)
    if known and puntaneva_side and known!=puntaneva_side:raise ValueError("Puntaneva ya tiene adscripción para la próxima temporada")
    old={ts.team_id:ts for d in sizes for ts in league_members(session,ss[d])}
    prior=next((ts.side for ts in old.values() if ts.team.city=="Puntaneva"),"W")
    pside=known or puntaneva_side or prior
    if pside not in ("W","E"):raise ValueError("Adscripción de Puntaneva inválida")
    side={i:pside if ts.team.city=="Puntaneva" else ts.side for i,ts in old.items()}
    if any(v not in ("W","E") for v in side.values()):raise ValueError("Falta adscripción territorial")
    previous={i:ts.group_number for i,ts in old.items()}
    tables={d:standings_groups(session,ss[d]) for d in sizes}
    dest={st.team_id:d for d,groups in tables.items() for table in groups.values() for st in table}
    original=dest.copy();teams={i:ts.team for i,ts in old.items()}
    def forced(i,d):return teams[i].parent_team_id is not None and dest[teams[i].parent_team_id]>=d
    def eligible(st,d):return dest[st.team_id]==d+1 and not forced(st.team_id,d)
    top=4 if gender=="M" else 2
    selected=[st.team_id for table in tables[2].values() for st in [st for st in table if eligible(st,1)][:top//2]]
    if len(selected)!=top:raise ValueError("No hay suficientes clubes elegibles en Segunda")
    for st in tables[1][1][-top:]:dest[st.team_id]=2
    for i in selected:dest[i]=1
    for d in range(2,len(sizes)):
        # sporting group champions as of old season, then administrative adjustments using next side.
        up=[]
        for table in tables[d+1].values():
            st=next((st for st in table if eligible(st,d)),None)
            if not st:raise ValueError("Grupo sin candidato elegible para ascender")
            up.append(st.team_id)
        for v in ("W","E"):
            cap=sizes[d][0]*sizes[d][1]//2
            upper=[i for i in dest if dest[i]==d and side[i]==v]
            must=[i for i in upper if forced(i,d)]
            u=[i for i in up if side[i]==v]
            need=len(upper)+len(u)-cap
            if need<len(must):
                extras=sorted([st for table in tables[d+1].values() for st in table if eligible(st,d) and side[st.team_id]==v and st.team_id not in up],key=quality)
                count=len(must)-need
                if len(extras)<count:raise ValueError("No hay suficientes ascensos compensatorios")
                extra=[st.team_id for st in extras[:count]];u+=extra;up+=extra;need+=count
            # Last-place teams first, then penultimates, etc.; PPG/GD per game for comparisons.
            ranked=sorted([(len(table)-j,st) for table in tables[d].values() for j,st in enumerate(table) if st.team_id in upper],key=lambda x:(x[0],tuple(-q for q in quality(x[1]))))
            down=must+[st.team_id for _,st in ranked if st.team_id not in must][:need-len(must)]
            if len(down)!=need:raise ValueError("No hay suficientes descensos deportivos para equilibrar grupo")
            for i in down:dest[i]=d+1
            for i in u:dest[i]=d
    changes=[]
    for i in list(dest):
        if forced(i,dest[i]):
            if gender!="M" or dest[i]!=6:raise ValueError("Conflicto de filiación no resuelto")
            t=teams[i];new=replace_dissolved_reserve(session,t,year+1)
            dest[new.id]=6;original[new.id]=6;teams[new.id]=new;side[new.id]=side[i];previous[new.id]=previous[i]
            changes.extend([{"team":t.name,"from":6,"to":None,"type":"dissolved","replacement":new.name},{"team":new.name,"from":None,"to":6,"type":"admitted","replaces":t.name}])
            del dest[i];del teams[i]
    if any(forced(i,dest[i]) for i in dest):raise ValueError("Conflicto de filiación no resuelto")
    for d,(ng,cap) in sizes.items():
        members=[teams[i] for i in dest if dest[i]==d]
        if d!=max(sizes) and len(members)!=ng*cap:raise ValueError("Cantidad incorrecta")
        s=new_season(session,cs[d],year+1)
        for g,group in assign_sinnoh(members,side,gender,d,previous).items():
            for t in group:session.add(TeamSeason(team=t,season=s,group_number=g,side=side[t.id],is_promoted=dest[t.id]<original[t.id],is_relegated=dest[t.id]>original[t.id]))
        session.flush();fixtures(session,s,gender,d,"SIN")
    nxt=seasons(session,year+1,gender,"SIN");cup=new_season(session,cs["cup"],year+1)
    enroll_cup(session,cup,{d:s for d,s in nxt.items() if isinstance(d,int)})
    moves=[{"team":teams[i].name,"from":original[i],"to":d} for i,d in dest.items() if d!=original[i]]
    from club_management import process_offseason
    process_offseason(session,"SIN",gender,year)
    session.commit();return moves+changes

def supercup_sinnoh(session,year,gender):
    prev=seasons(session,year-1,gender,"SIN")
    if not prev.get(1) or not prev[1].is_finished or not prev.get("cup") or not prev["cup"].is_finished:raise ValueError("Termina la liga y Copa del año anterior")
    comp=competitions(session,gender,"SIN")["supercopa"]
    exists=session.query(Season).filter_by(competition_id=comp.id,name=str(year)).first()
    if exists:return exists
    table=standings_groups(session,prev[1])[1]
    champ=table[0].team
    sides={ts.team_id:ts.side for ts in league_members(session,prev[1])}
    final=session.query(Match).filter_by(season_id=prev["cup"].id,round=MatchRound.FINAL).one()
    cupchamp=winner(final);cuprunner=final.away_team if final.home_team_id==cupchamp.id else final.home_team
    used={champ.id,cupchamp.id,cuprunner.id}
    territorial=next((st.team for st in table if st.team_id not in used and sides[st.team_id]!=sides[champ.id]),None)
    if not territorial:raise ValueError("No hay representante territorial elegible")
    used.add(territorial.id)
    def fill(t,taken):
        if t.id not in taken:return t
        return next(st.team for st in table if st.team_id not in used and st.team_id not in taken)
    # Original slot pairing; replace duplicate cup slot by next unused league club.
    a=champ;b=fill(cupchamp,{a.id});c=fill(cuprunner,{a.id,b.id});e=territorial
    s=new_season(session,comp,year);runner=LeagueRunner(session)
    session.add_all([TeamSeason(season=s,team=t,side=sides.get(t.id)) for t in (a,b,c,e)])
    divs={t.id:1 for t in (a,b,c,e)}
    venue="Jubileo" if year%2==0 else "Corazón"
    def game(x,y,label,n,day):return knockout(session,runner,s,x,y,f"Supercopa|{label}|Sede: {venue}",n,datetime(year,1,day),divs,True)
    win1=game(a,c,"Semifinal 1",4,7);win2=game(b,e,"Semifinal 2",4,7)
    game(win1,win2,"Final",2,10)
    s.is_finished=True;session.commit();return s
