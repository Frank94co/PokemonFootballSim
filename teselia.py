"""Teselia: national ladders, direct playoff berth, female reserve rules and final four."""
from kanto import *

def assign_teselia(teams,gender,d,previous):
    ng,cap=TESELIA.sizes[gender][d];groups={i:[] for i in range(1,ng+1)}
    if ng==1:return {1:teams}
    def preferred(t):
        i=TESELIA.territories.index(t.territory)
        if ng==4:return [i//2+1]
        width=ng//8
        return list(range(i*width+1,(i+1)*width+1))
    for t in sorted(teams,key=lambda t:t.id):
        p=preferred(t);old=previous.get(t.id)
        if old in p:p=[old]+[x for x in p if x!=old]
        fallback=sorted(groups,key=lambda g:(min(abs(g-x) for x in p),len(groups[g]),g))
        g=next(g for g in p+fallback if len(groups[g])<cap);groups[g].append(t)
    return groups

def resolve_teselia(session,year,gender):
    sizes=TESELIA.sizes[gender];ss=seasons(session,year,gender,"TES");cs=competitions(session,gender,"TES")
    if any(isinstance(k,int) or k=="cup" for k in seasons(session,year+1,gender,"TES")):raise ValueError("La próxima temporada ya existe")
    if any(d not in ss or not ss[d].is_finished for d in sizes) or not ss.get("cup") or not ss["cup"].is_finished:raise ValueError("Termina todas las ligas y la Copa antes del cierre")
    tables={d:standings_groups(session,ss[d]) for d in sizes}
    dest={st.team_id:d for d,groups in tables.items() for table in groups.values() for st in table}
    teams={st.team_id:st.team for groups in tables.values() for table in groups.values() for st in table}
    original=dest.copy();previous={ts.team_id:ts.group_number for d in sizes for ts in league_members(session,ss[d])}
    runner=LeagueRunner(session)
    def forced(i,d):return teams[i].parent_team_id is not None and dest[teams[i].parent_team_id]>=d
    def eligible(st,d):return dest[st.team_id]==d+1 and not forced(st.team_id,d)
    # D1: bottom 3; highest eligible two in D2 and four remaining playoff candidates.
    ordered=[st.team for st in tables[2][1] if eligible(st,1)]
    if len(ordered)<6:raise ValueError("No hay seis clubes elegibles para ascenso a Primera")
    top=ordered[:2];p=ordered[2:6]
    x=play_two(session,runner,ss[2],p[0],p[3],"Semifinal de ascenso 1",0)
    y=play_two(session,runner,ss[2],p[1],p[2],"Semifinal de ascenso 2",0)
    champ=knockout(session,runner,ss[2],x,y,"Final de ascenso",2,datetime(year,11,22),{x.id:2,y.id:2},True,MatchRound.PLAYOFF_ROUND)
    for st in tables[1][1][-3:]:dest[st.team_id]=2
    for t in top+[champ]:dest[t.id]=1
    # Subsequent boundaries: normal relegation quotas, forced reserve relegation first.
    for d in range(2,6):
        upper=tables[d];lower=tables[d+1]
        required=sizes[d+1][0]
        flats=[st for table in upper.values() for st in table]
        if d==2:normal=upper[1][-4:]
        elif d==5 and gender=="F":
            normal=[table[-1] for table in upper.values()]
            normal += [max((upper[g][-2],upper[g+1][-2]),key=rankkey) for g in range(1,17,2)]
        else:normal=[st for table in upper.values() for st in table[-2:]]
        must=[st.team_id for st in flats if dest[st.team_id]==d and forced(st.team_id,d)]
        down=list(must)
        for st in normal+sorted(flats,key=rankkey,reverse=True):
            if len(down)>=required:break
            if st.team_id not in down and dest[st.team_id]==d:down.append(st.team_id)
        if len(down)<required:raise ValueError("Descensos insuficientes para mantener cupos")
        # Establish lower destinations before selecting promotions.
        for i in down:dest[i]=d+1
        up=[]
        for table in lower.values():
            st=next((st for st in table if eligible(st,d)),None)
            if st is None:raise ValueError("Grupo sin candidato elegible")
            up.append(st.team_id)
        extra=sorted([st for table in lower.values() for st in table if eligible(st,d) and st.team_id not in up],key=rankkey)
        up.extend(st.team_id for st in extra[:len(down)-len(up)])
        if len(up)!=len(down):raise ValueError("No hay suficientes ascensos compensatorios")
        for i in up:dest[i]=d
    changes=[]
    for i in list(dest):
        if forced(i,dest[i]):
            if dest[i]!=6:raise ValueError("Conflicto de filiación no resuelto")
            old=teams[i];new=replace_dissolved_reserve(session,old,year+1)
            dest[new.id]=6;original[new.id]=6;teams[new.id]=new;previous[new.id]=previous[i]
            changes.extend([{"team":old.name,"from":6,"to":None,"type":"dissolved","replacement":new.name},{"team":new.name,"from":None,"to":6,"type":"admitted","replaces":old.name}])
            del dest[i];del teams[i]
    if any(forced(i,dest[i]) for i in dest):raise ValueError("Conflicto de filiación no resuelto")
    for d,(ng,cap) in sizes.items():
        members=[teams[i] for i in dest if dest[i]==d]
        if len(members)!=ng*cap:raise ValueError("Cantidad incorrecta en división "+str(d))
        s=new_season(session,cs[d],year+1)
        for gr,group in assign_teselia(members,gender,d,previous).items():
            for t in group:session.add(TeamSeason(team=t,season=s,group_number=gr,is_promoted=dest[t.id]<original[t.id],is_relegated=dest[t.id]>original[t.id]))
        session.flush();fixtures(session,s,gender,d,"TES")
    nxt=seasons(session,year+1,gender,"TES");cup=new_season(session,cs["cup"],year+1)
    enroll_cup(session,cup,{d:s for d,s in nxt.items() if isinstance(d,int)})
    moves=[{"team":teams[i].name,"from":original[i],"to":d} for i,d in dest.items() if d!=original[i]]
    from club_management import process_offseason
    process_offseason(session,"TES",gender,year)
    session.commit();return moves+changes

def supercup_teselia(session,year,gender):
    prev=seasons(session,year-1,gender,"TES")
    if not prev.get(1) or not prev[1].is_finished or not prev.get("cup") or not prev["cup"].is_finished:raise ValueError("Termina la liga y Copa del año anterior")
    comp=competitions(session,gender,"TES")["supercopa"]
    exists=session.query(Season).filter_by(competition_id=comp.id,name=str(year)).first()
    if exists:return exists
    table=standings_groups(session,prev[1])[1]
    a,b=table[0].team,table[1].team
    final=session.query(Match).filter_by(season_id=prev["cup"].id,round=MatchRound.FINAL).one()
    c=winner(final);e=final.away_team if final.home_team_id==c.id else final.home_team
    used={a.id,b.id,c.id,e.id};taken={a.id,b.id}
    def fill(t):
        if t.id not in taken:taken.add(t.id);return t
        t=next(st.team for st in table if st.team_id not in used and st.team_id not in taken)
        taken.add(t.id);return t
    c,e=fill(c),fill(e)
    s=new_season(session,comp,year);runner=LeagueRunner(session)
    session.add_all([TeamSeason(season=s,team=t) for t in (a,b,c,e)])
    divs={t.id:1 for t in (a,b,c,e)}
    venue=["Porcelana","Mayólica","Fayenza","Caolín"][year%4]
    # Both branches same host and weekend, staggered dates.
    weekend=datetime(year,1,7)
    weekend+=timedelta(days=(5-weekend.weekday())%7)
    def game(x,y,label,n,day):return knockout(session,runner,s,x,y,f"Supercopa|{label}|Sede: {venue}",n,(weekend+timedelta(days=day)).replace(hour=19 if gender=="M" else 15),divs,True)
    x=game(a,e,"Semifinal 1",4,0);y=game(b,c,"Semifinal 2",4,0)
    game(x,y,"Final",2,1);s.is_finished=True;session.commit();return s
