"""Paldea: calendario partido agosto-junio, ascensos, filiales y copas."""
from kanto import *
from functools import lru_cache
LEAGUE_NAMES={"M":("Primera División","Segunda División","Primera Federación","Segunda Federación","Tercera Federación","Regional Preferente"),
              "F":("Primera División Femenina","Segunda División Femenina","Primera Federación Femenina","Segunda Federación Femenina","Tercera Federación Femenina")}
KEY="territorial:federacion"
@lru_cache(maxsize=1)
def catalogue():return json.loads(Path(__file__).with_name("catalogo_paldea.json").read_text(encoding="utf8"))
def weekday(y,m,d,wd):
    t=datetime(y,m,d,19);return t+timedelta(days=(wd-t.weekday())%7)
def create_extra(session,country,gender,year):
    c=Competition(country=country,name="Copa Federación"+(" Femenina" if gender=="F" else ""),short_name=KEY,type=CompetitionType.CUP,gender=gender)
    session.add(c);session.flush();return new_season(session,c,year)
def enroll_extra(session,ss,gender):
    enroll_cup(session,ss[KEY],{d:ss[d] for d in range(3,6)})
def group_names(n):
    if n==1:return {1:"Paldea"}
    if n==2:return {1:"Occidente y Meseta",2:"Oriente y Norte"}
    if n==4:return {1:"Meseta",2:"Suroeste",3:"Noroeste y Norte",4:"Este"}
    w=n//8
    return {i*w+j+1:t+(f" {j+1}" if w>1 else "") for i,t in enumerate(PALDEA.territories) for j in range(w)}
def preferred(t,n):
    i=PALDEA.territories.index(t.territory)
    if n<=8:return [i//(8//n)+1]
    return list(range(i*(n//8)+1,(i+1)*(n//8)+1))
def assign_paldea(teams,g,d,previous):
    n,cap=PALDEA.sizes[g][d];groups={i:[] for i in range(1,n+1)};overflow=[]
    for t in sorted(teams,key=lambda t:(previous.get(t.id) not in preferred(t,n),t.id)):
        p=preferred(t,n);old=previous.get(t.id)
        if old in p:p=[old]+[i for i in p if i!=old]
        avail=[i for i in p if len(groups[i])<cap]
        if avail:groups[avail[0]].append(t)
        else:overflow.append(t)
    for t in overflow:
        p=preferred(t,n);i=min((i for i in groups if len(groups[i])<cap),key=lambda i:(min(abs(i-j) for j in p),len(groups[i]),i));groups[i].append(t)
    if any(len(v)!=cap for v in groups.values()):raise ValueError("Cupos territoriales incorrectos")
    return groups

def two_leg(session,runner,s,high,low,label,date,kind,bracket=0,notes_prefix=""):
    """Ida y vuelta, sin gol visitante; la vuelta se disputa en casa del mejor clasificado."""
    games=[]
    for i,(h,a) in enumerate([(low,high),(high,low)]):
        m=Match(season=s,home_team=h,away_team=a,round=kind,status=MatchStatus.SCHEDULED,scheduled_at=date+timedelta(days=7*i),
                notes=f"{notes_prefix}{label} ({'vuelta' if i else 'ida'})",is_second_leg=bool(i))
        if i:m.first_leg=games[0]
        session.add(m);session.flush();runner.simulate_match(m);games.append(m)
    h=games[0].away_score+games[1].home_score;a=games[0].home_score+games[1].away_score
    games[1].notes+=f"|global {h}-{a}"
    if h==a:
        ph,pa=penalties(high,low);games[1].notes+=f"|pen|{ph}-{pa}|";h,a=ph,pa
    return high if h>a else low

def playoff(session,runner,s,candidates,group,professional):
    a,b,c,d=candidates;y=int(s.name)+1;date=weekday(y,6,1,0);label=f"Ascenso grupo {group}"
    if professional:
        x=two_leg(session,runner,s,a,d,label+" semifinal 1",date,MatchRound.PLAYOFF_ROUND)
        z=two_leg(session,runner,s,b,c,label+" semifinal 2",date,MatchRound.PLAYOFF_ROUND)
        x,z=sorted([x,z],key=candidates.index)
        return two_leg(session,runner,s,x,z,label+" final",date+timedelta(days=14),MatchRound.PLAYOFF_ROUND)
    divs={t.id:s.competition.division for t in candidates}
    def game(h,a,stage,t):
        return knockout(session,runner,s,h,a,label+" "+stage,0,t,divs,False,MatchRound.PLAYOFF_ROUND)
    x=game(a,d,"semifinal 1",date);z=game(b,c,"semifinal 2",date)
    x,z=sorted([x,z],key=candidates.index)
    return game(x,z,"final",date+timedelta(days=7))

def resolve_paldea(session,year,gender):
    sizes=PALDEA.sizes[gender];ss=seasons(session,year,gender,"PAL");cs=competitions(session,gender,"PAL")
    if any(isinstance(k,int) for k in seasons(session,year+1,gender,"PAL")):raise ValueError("La próxima temporada ya existe")
    if any(k not in ss or not ss[k].is_finished for k in [*sizes,"cup",KEY]):raise ValueError("Termina ligas y copas antes del cierre")
    tables={d:standings_groups(session,ss[d]) for d in sizes}
    dest={st.team_id:d for d,groups in tables.items() for table in groups.values() for st in table}
    original=dest.copy();teams={st.team_id:st.team for groups in tables.values() for table in groups.values() for st in table}
    previous={ts.team_id:ts.group_number for d in sizes for ts in league_members(session,ss[d])};runner=LeagueRunner(session)
    def forced(i,d):
        p=teams[i].parent_team_id
        return p is not None and dest[p]>=d
    for d in range(1,max(sizes)):
        upper,lower=tables[d],tables[d+1]
        quota=(3 if d==1 else 4) if gender=="M" else 2
        down=[]
        for table in upper.values():
            already=[st.team_id for st in table if dest[st.team_id]==d and forced(st.team_id,d)]
            normal=[st.team_id for st in reversed(table) if dest[st.team_id]==d and st.team_id not in already]
            down.extend(already+normal[:max(0,quota-len(already))])
        for i in down:dest[i]=d+1
        def eligible(st):
            return dest[st.team_id]==d+1 and not forced(st.team_id,d)
        up=[]
        direct=2 if gender=="M" and d==1 else 1
        promotion=gender=="M" or d==1
        for group,table in lower.items():
            elig=[st.team for st in table if eligible(st)]
            if len(elig)<direct+(4 if promotion else 0):raise ValueError("No hay suficientes candidatos elegibles en el grupo")
            up.extend(t.id for t in elig[:direct])
            if promotion:
                vict=playoff(session,runner,ss[d+1],elig[direct:direct+4],group,d==1)
                up.append(vict.id)
        extra=[st.team_id for st in sorted([st for table in lower.values() for st in table],key=rankkey) if eligible(st) and st.team_id not in up]
        up.extend(extra[:len(down)-len(up)])
        if len(up)!=len(down):raise ValueError("No hay suficientes ascensos compensatorios")
        for i in up:dest[i]=d
    last=max(sizes);changes=[]
    for i in list(dest):
        if not forced(i,dest[i]):continue
        if dest[i]!=last:raise ValueError("Conflicto filial fuera de última categoría")
        old=teams[i];new=replace_dissolved_reserve(session,old,year+1,last)
        dest[new.id]=last;original[new.id]=last;teams[new.id]=new;previous[new.id]=previous[i]
        del dest[i];del teams[i]
        changes.extend([{"team":old.name,"from":last,"to":None,"type":"dissolved","replacement":new.name},{"team":new.name,"from":None,"to":last,"type":"admitted","replaces":old.name}])
    if any(forced(i,d) for i,d in dest.items()):raise ValueError("Filiación incorrecta")
    for d,(ng,cap) in sizes.items():
        members=[teams[i] for i in dest if dest[i]==d]
        if len(members)!=ng*cap:raise ValueError("Cupos incorrectos")
        s=new_season(session,cs[d],year+1)
        for group,ts in assign_paldea(members,gender,d,previous).items():
            for t in ts:session.add(TeamSeason(team=t,season=s,group_number=group,is_promoted=d<original[t.id],is_relegated=d>original[t.id]))
        session.flush();fixtures(session,s,gender,d,"PAL")
    nxt=seasons(session,year+1,gender,"PAL")
    for k in ("cup",KEY):nxt[k]=new_season(session,cs[k],year+1)
    enroll_cup(session,nxt["cup"],{d:nxt[d] for d in sizes});enroll_extra(session,nxt,gender)
    moves=[{"team":teams[i].name,"from":original[i],"to":d} for i,d in dest.items() if d!=original[i]]
    from club_management import process_offseason
    process_offseason(session,"PAL",gender,year)
    session.commit();return moves+changes

VENUES=("Estadio neutral de Meseta","Estadio neutral de Cántara","Estadio neutral de Leudal","Estadio neutral de Marinada")
def simulate_paldea_cups(session,year,gender):
    ss=seasons(session,year,gender,"PAL");runner=LeagueRunner(session)
    for key in ("cup",KEY):
        s=ss[key]
        if s.is_finished:continue
        if s.matches:raise ValueError("Copa incompleta")
        members=league_members(session,s);divs={t.team_id:t.group_number for t in members};entrants=[t.team for t in members]
        fed=key==KEY;wd=1 if fed else 2;step=0;venue=VENUES[(year+int(fed)+(gender=="F"))%4]
        def reduce(active,target,label,date,n=0,neutral=False,prelim=False):
            active=list(active);random.shuffle(active)
            if prelim:active.sort(key=lambda t:divs[t.id],reverse=True)
            count=len(active)-target
            assert 0<=count<=len(active)//2,(len(active),target)
            bye=active[2*count:]
            for i in range(0,2*count,2):
                bye.append(knockout(session,runner,s,active[i],active[i+1],f"{date:%Y%m%d}|{label}"+(f"|Sede: {venue}" if neutral else ""),n,date,divs,neutral))
            return bye
        if fed:
            pools=[[t for t in entrants if PALDEA.territories.index(t.territory)==i] for i in range(8)]
            q=[min(4,len(p)) for p in pools]
            while sum(q)<32:
                i=max((i for i in range(8) if len(pools[i])>q[i]),key=lambda i:len(pools[i])-q[i]);q[i]+=1
            active=[]
            for i,p in enumerate(pools):
                r=0
                while len(p)>q[i]:
                    p=reduce(p,max(q[i],(len(p)+1)//2),f"Preliminar {PALDEA.territories[i]} {r+1}",weekday(year,10,1,wd)+timedelta(weeks=2*r),prelim=True);r+=1
                active+=p
        else:
            direct=[t for t in entrants if divs[t.id]<=2];p=[t for t in entrants if divs[t.id]>2]
            target=64-len(direct)
            while len(p)>target:
                p=reduce(p,max(target,(len(p)+1)//2),f"Preliminar {step+1}",weekday(year,10,1,wd)+timedelta(weeks=2*step),prelim=True);step+=1
            active=direct+p
        while len(active)>1:
            n=len(active);labels={64:"Ronda de 64",32:"Dieciseisavos",16:"Octavos",8:"Cuartos",4:"Semifinales",2:"Final"}
            month={64:1,32:1,16:2,8:3,4:4,2:5}[n];day={64:1,32:22,16:12,8:12,4:1,2:12}[n]
            date=weekday(year+1,month,day,wd)
            if n==4 and not fed and gender=="M":
                random.shuffle(active);winners=[]
                for i in (0,2):
                    a,b=active[i:i+2]
                    # Inferior hosts the first leg; same division determined by draw.
                    if divs[a.id]>divs[b.id]:a,b=b,a
                    winners.append(two_leg(session,runner,s,a,b,f"Semifinal {i//2+1}",date,MatchRound.SEMIFINAL,notes_prefix=f"{date:%Y%m%d}|"))
                active=winners
            else:active=reduce(active,n//2,labels[n],date,n,neutral=n==2)
        s.is_finished=True
    session.commit()

def supercup_paldea(session,year,gender):
    cs=competitions(session,gender,"PAL");prev=seasons(session,year-1,gender,"PAL")
    if not prev.get(1) or not prev[1].is_finished or not prev.get("cup") or not prev["cup"].is_finished:raise ValueError("Termina la liga y Copa anterior")
    exists=session.query(Season).filter_by(competition_id=cs["supercopa"].id,name=str(year)).first()
    if exists:return exists
    table=standings_groups(session,prev[1])[1];final=session.query(Match).filter_by(season_id=prev["cup"].id,round=MatchRound.FINAL).one()
    champ=winner(final);runnerup=final.away_team if champ.id==final.home_team_id else final.home_team
    entrants=[]
    for t in [table[0].team,table[1].team,champ,runnerup]+[x.team for x in table]:
        if t.id not in [v.id for v in entrants]:entrants.append(t)
        if len(entrants)==4:break
    s=new_season(session,cs["supercopa"],year);session.add_all([TeamSeason(season=s,team=t) for t in entrants])
    runner=LeagueRunner(session);divs={t.id:1 for t in entrants};date=weekday(year+1,1,8,3);venue=VENUES[year%4]
    a=knockout(session,runner,s,entrants[0],entrants[3],f"Supercopa|Semifinal 1|Sede: {venue}",4,date,divs,True)
    b=knockout(session,runner,s,entrants[1],entrants[2],f"Supercopa|Semifinal 2|Sede: {venue}",4,date,divs,True)
    knockout(session,runner,s,a,b,f"Supercopa|Final|Sede: {venue}",2,date+timedelta(days=7),divs,True)
    s.is_finished=True;session.commit();return s
