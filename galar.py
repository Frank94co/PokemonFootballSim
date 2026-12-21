"""Galar: pyramids, staged FA Cup, regional reallocation, promotion play-offs."""
from kanto import *
from functools import lru_cache

LEAGUE_NAMES={"M":("Galar Premier League","Championship","League One","League Two","National League","National League North / South","Regional Premier Divisions","Regional First Divisions","County Premier Leagues","County First Leagues"),
"F":("Women's Super League","Women's Championship","Women's National Premier League","Women's National League","Women's Regional Leagues","Women's County Leagues")}
EXTRAS={"M":{"territorial:leaguecup":("Galar League Cup",1,4),"territorial:leaguetrophy":("Galar League Trophy",3,4),"territorial:fat":("Galar FA Trophy",5,8),"territorial:fav":("Galar FA Vase",9,10)},
"F":{"territorial:leaguecup":("Women's League Cup",1,2)}}
VENUE="Estadio de Puntera"
@lru_cache(maxsize=1)
def catalogue():return json.loads(Path(__file__).with_name("catalogo_galar.json").read_text(encoding="utf8"))
def create_extra_cups(session,country,gender,year):
    result={}
    for key,(label,a,b) in EXTRAS[gender].items():
        c=Competition(country=country,name=label,short_name=key,type=CompetitionType.CUP,gender=gender)
        session.add(c);session.flush();result[key]=new_season(session,c,year)
    return result
def enroll_extra(session,ss,gender):
    for key,(label,a,b) in EXTRAS[gender].items():
        enroll_cup(session,ss[key],{d:ss[d] for d in range(a,b+1)})
def group_names(ng):
    if ng==1:return {1:"Galar"}
    if ng==2:return {1:"North",2:"South"}
    if ng==4:return {1:"Northeast",2:"Northwest",3:"South Central",4:"Southeast"}
    w=ng//8
    return {i*w+j+1:territory+(f" {j+1}" if w>1 else "") for i,territory in enumerate(GALAR.territories) for j in range(w)}
def preferred(t,ng):
    i=GALAR.territories.index(t.territory)
    if ng<=8:return [i//(8//ng)+1]
    w=ng//8;return list(range(i*w+1,(i+1)*w+1))
def assign_galar(teams,gender,d,previous):
    ng,cap=GALAR.sizes[gender][d]
    groups={i:[] for i in range(1,ng+1)};overflow=[]
    for t in sorted(teams,key=lambda t:(previous.get(t.id) not in preferred(t,ng),t.id)):
        pref=preferred(t,ng);old=previous.get(t.id)
        if old in pref:pref=[old]+[i for i in pref if i!=old]
        opts=[i for i in pref if len(groups[i])<cap]
        if opts:groups[opts[0]].append(t)
        else:overflow.append(t)
    for t in overflow:
        p=preferred(t,ng);g=min((i for i in groups if len(groups[i])<cap),key=lambda i:(min(abs(i-x) for x in p),len(groups[i]),i));groups[g].append(t)
    assert all(len(v)==cap for v in groups.values())
    return groups

def promotion_playoff(session,runner,s,table,first,num,group,kind):
    """Professional ties home/away; NL 6 team stepladder; regional one-leg ties."""
    candidates=[x.team for x in table[first-1:first-1+num]]
    divs={t.id:s.competition.division for t in candidates};year=int(s.name)
    def game(a,b,label,date,neutral=False):
        return knockout(session,runner,s,a,b,f"Ascenso grupo {group}: {label}"+(f"|Sede: {VENUE}" if neutral else ""),0,date,divs,neutral,MatchRound.PLAYOFF_ROUND)
    if num==6:
        a,b,c,d,e,f=candidates
        prelim1=game(c,f,"previa 4.º–7.º",datetime(year,12,1))
        prelim2=game(d,e,"previa 5.º–6.º",datetime(year,12,1))
        x=game(a,prelim2,"semifinal 1",datetime(year,12,8))
        y=game(b,prelim1,"semifinal 2",datetime(year,12,8))
        return game(x,y,"final",datetime(year,12,16),True)
    a,b,c,d=candidates
    if kind=="professional":
        x=play_two(session,runner,s,a,d,f"Ascenso grupo {group}: semifinal 1",30)
        y=play_two(session,runner,s,b,c,f"Ascenso grupo {group}: semifinal 2",30)
        return game(x,y,"final",datetime(year,12,16),True)
    x=game(a,d,"semifinal 1",datetime(year,12,1));y=game(b,c,"semifinal 2",datetime(year,12,1))
    # better seed hosts the regional final
    x,y=sorted([x,y],key=candidates.index)
    return game(x,y,"final",datetime(year,12,8))

def resolve_galar(session,year,gender):
    sizes=GALAR.sizes[gender];ss=seasons(session,year,gender,"GAL");cs=competitions(session,gender,"GAL")
    if any(isinstance(k,int) for k in seasons(session,year+1,gender,"GAL")):raise ValueError("La siguiente temporada ya existe")
    if any(k not in ss or not ss[k].is_finished for k in [*sizes,"cup",*EXTRAS[gender]]):raise ValueError("Termina ligas y copas antes del cierre")
    tables={d:standings_groups(session,ss[d]) for d in sizes}
    dest={st.team_id:d for d,groups in tables.items() for table in groups.values() for st in table}
    teams={st.team_id:st.team for groups in tables.values() for table in groups.values() for st in table};original=dest.copy()
    previous={ts.team_id:ts.group_number for d in sizes for ts in league_members(session,ss[d])}
    runner=LeagueRunner(session)
    for d in range(1,max(sizes)):
        upper,lower=tables[d],tables[d+1];up=[]
        if gender=="F":
            direct=2 if d==1 else 1
            for table in lower.values():up.extend(st.team_id for st in table[:direct])
        else:
            direct={1:2,2:2,3:3,4:1}.get(d,1)
            num=6 if d in (4,5) else 4
            for group,table in lower.items():
                up.extend(st.team_id for st in table[:direct])
                p=promotion_playoff(session,runner,ss[d+1],table,direct+1,num,group,"professional" if d<=3 else "national" if d<=5 else "regional")
                up.append(p.id)
        per=len(up)//len(upper);assert per*len(upper)==len(up)
        down=[st.team_id for table in upper.values() for st in table[-per:]]
        assert len(up)==len(down) and all(dest[x]==d for x in down) and all(dest[x]==d+1 for x in up)
        for i in down:dest[i]=d+1
        for i in up:dest[i]=d
    for d,(ng,cap) in sizes.items():
        members=[teams[i] for i in dest if dest[i]==d];assert len(members)==ng*cap
        s=new_season(session,cs[d],year+1)
        for gr,group in assign_galar(members,gender,d,previous).items():
            for t in group:session.add(TeamSeason(team=t,season=s,group_number=gr,is_promoted=d<original[t.id],is_relegated=d>original[t.id]))
        session.flush();fixtures(session,s,gender,d,"GAL")
    nxt=seasons(session,year+1,gender,"GAL")
    for k in ("cup",*EXTRAS[gender]):nxt[k]=new_season(session,cs[k],year+1)
    enroll_cup(session,nxt["cup"],{d:nxt[d] for d in sizes});enroll_extra(session,nxt,gender)
    moves=[{"team":teams[i].name,"from":original[i],"to":d} for i,d in dest.items() if d!=original[i]]
    from club_management import process_offseason
    process_offseason(session,"GAL",gender,year)
    session.commit();return moves

def simulate_galar_cups(session,year,gender):
    ss=seasons(session,year,gender,"GAL");runner=LeagueRunner(session)
    for index,key in enumerate(("cup",*EXTRAS[gender])):
        s=ss[key]
        if s.is_finished:continue
        if session.query(Match).filter_by(season_id=s.id).count():raise ValueError("Copa incompleta")
        members=league_members(session,s);divs={ts.team_id:ts.group_number for ts in members};teams=[ts.team for ts in members]
        step=0
        def play(active,target,label,bracket=0,seeded=False):
            nonlocal step
            active=list(active);random.shuffle(active)
            if seeded:active.sort(key=lambda t:divs[t.id],reverse=True)
            count=len(active)-target;assert 0<=count<=len(active)//2,(len(active),target)
            rest=active[2*count:]
            # Each cup occupies a different weekday; final venue recorded, no home advantage.
            start=datetime(year,2,1,18);start+=timedelta(days=(index-start.weekday())%7)
            date=start+timedelta(weeks=2*step)
            if bracket==2 and key in ("territorial:fat","territorial:fav"):
                friday=datetime(year,7,24,18);friday+=timedelta(days=(4-friday.weekday())%7)
                date=friday+timedelta(days=2 if key=="territorial:fav" else 0)
            for i in range(0,2*count,2):
                a,b=active[i:i+2];neutral=bracket==2
                rest.append(knockout(session,runner,s,a,b,f"{step:02}|{label}"+(f"|Sede: {VENUE}" if neutral else ""),bracket,date,divs,neutral))
            step+=1;return rest
        def reduce(active,target):
            n=1
            while len(active)>target:
                active=play(active,max(target,(len(active)+1)//2),f"Preliminar {n}",seeded=n==1);n+=1
            return active
        if key=="cup" and gender=="M":
            direct=[t for t in teams if divs[t.id]<=2];middle=[t for t in teams if divs[t.id] in (3,4)]
            active=reduce([t for t in teams if divs[t.id]>=5],32)+middle
            active=play(active,40,"Primera ronda (80)")
            active=play(active,20,"Segunda ronda (40)")+direct
        elif key=="cup":
            direct=[t for t in teams if divs[t.id]<=2]
            active=reduce([t for t in teams if divs[t.id]>=3],64-len(direct))+direct
        elif key=="territorial:leaguecup" and gender=="M":
            direct=[t for t in teams if divs[t.id]==1]
            active=reduce([t for t in teams if divs[t.id]>1],64-len(direct))+direct
        else:
            active=reduce(teams,2**int(math.log2(len(teams))))
        while len(active)>1:
            n=len(active)
            label={64:"Tercera ronda (64)" if key=="cup" and gender=="M" else "Ronda de 64",32:"Ronda de 32",16:"Octavos",8:"Cuartos",4:"Semifinales",2:"Final"}.get(n,f"Ronda de {n}")
            active=play(active,n//2,label,n)
        s.is_finished=True
    session.commit()
def supercup_galar(session,year,gender):
    prev=seasons(session,year-1,gender,"GAL")
    if not prev.get(1) or not prev[1].is_finished or not prev.get("cup") or not prev["cup"].is_finished:raise ValueError("Termina la liga y Copa anterior")
    comp=competitions(session,gender,"GAL")["supercopa"]
    exists=session.query(Season).filter_by(competition_id=comp.id,name=str(year)).first()
    if exists:return exists
    table=standings_groups(session,prev[1])[1];a=table[0].team
    b=winner(session.query(Match).filter_by(season_id=prev["cup"].id,round=MatchRound.FINAL).one())
    if a.id==b.id:b=table[1].team
    s=new_season(session,comp,year);session.add_all([TeamSeason(season=s,team=t) for t in (a,b)])
    knockout(session,LeagueRunner(session),s,a,b,f"Supercopa|Final|Sede: {VENUE}",2,datetime(year,1,1),{a.id:1,b.id:1},True)
    s.is_finished=True;session.commit();return s
