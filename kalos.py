"""Ligas A–F, promoción escalonada, copas y filiales de Kalos."""
from kanto import *
from functools import lru_cache

MACROS=("Centre","Littoral","Montagnes")
KEYS=tuple("territorial:"+v for v in MACROS)
@lru_cache(maxsize=1)
def catalogue():
    return json.loads(Path(__file__).with_name("catalogo_kalos.json").read_text(encoding="utf8"))
def city_fr(city):
    return next((x["city_fr"] for x in catalogue()["locations"] if x["city"]==city),city)
def macro(team):
    return KALOS.territories.index(team.territory)//2
def create_territorial(session,country,gender,year):
    result={}
    for key,label in zip(KEYS,("du Centre","du Littoral","des Montagnes")):
        c=Competition(country=country,name="Coupe "+label+(" Féminine" if gender=="F" else ""),short_name=key,type=CompetitionType.CUP,gender=gender)
        session.add(c);session.flush();result[key]=new_season(session,c,year)
    return result
def enroll_territorial(session,ss,gender):
    for d in KALOS.sizes[gender]:
        if d<(4 if gender=="M" else 3):continue
        for t in league_members(session,ss[d]):
            if t.team.parent_team_id is None:
                session.add(TeamSeason(season=ss[KEYS[macro(t.team)]],team=t.team,group_number=d))
    session.flush()

def assign_kalos(teams,gender,d,previous):
    ng,cap=KALOS.sizes[gender][d]
    buckets={i:[] for i in range(1,ng+1)}
    def pref(t):
        i=KALOS.territories.index(t.territory)
        if ng==1:return [1]
        if ng==3:return [i//2+1]
        width=ng//6
        return list(range(i*width+1,(i+1)*width+1))
    # Fill each native district before assigning its overflow to nearest groups.
    overflow=[]
    for t in sorted(teams,key=lambda t:(previous.get(t.id) not in pref(t),t.id)):
        choices=pref(t);old=previous.get(t.id)
        if old in choices:choices=[old]+[x for x in choices if x!=old]
        avail=[x for x in choices if len(buckets[x])<cap]
        if avail:buckets[avail[0]].append(t)
        else:overflow.append(t)
    for t in overflow:
        avail=[x for x in buckets if len(buckets[x])<cap]
        g=min(avail,key=lambda x:(min(abs(x-p) for p in pref(t)),len(buckets[x]),x))
        buckets[g].append(t)
    return buckets

def resolve_kalos(session,year,gender):
    sizes=KALOS.sizes[gender];ss=seasons(session,year,gender,"KAL");cs=competitions(session,gender,"KAL")
    if any(isinstance(k,int) for k in seasons(session,year+1,gender,"KAL")):raise ValueError("La próxima temporada ya existe")
    if any(k not in ss or not ss[k].is_finished for k in [*sizes,"cup",*KEYS]):raise ValueError("Termina las ligas y todas las copas antes del cierre")
    tables={d:standings_groups(session,ss[d]) for d in sizes}
    dest={st.team_id:d for d,groups in tables.items() for table in groups.values() for st in table}
    teams={st.team_id:st.team for groups in tables.values() for table in groups.values() for st in table}
    original=dest.copy();previous={ts.team_id:ts.group_number for d in sizes for ts in league_members(session,ss[d])}
    runner=LeagueRunner(session)
    def forced(i,d):
        p=teams[i].parent_team_id
        return p is not None and dest[p]>=d
    def eligible(st,d):return dest[st.team_id]==d+1 and not forced(st.team_id,d)
    for d in range(1,max(sizes)):
        upper,lower=tables[d],tables[d+1]
        quota=2 if d==1 else sizes[d+1][0]
        flats=[st for table in upper.values() for st in table]
        normals=[st for table in upper.values() for st in table[-(3 if d==2 else 2):]]
        down=[st.team_id for st in flats if dest[st.team_id]==d and forced(st.team_id,d)]
        for st in normals+sorted(flats,key=rankkey,reverse=True):
            if len(down)>=quota:break
            if st.team_id not in down and dest[st.team_id]==d:down.append(st.team_id)
        for i in down:dest[i]=d+1
        up=[]
        for table in lower.values():
            eligible_ids=[st.team_id for st in table if eligible(st,d)]
            q=2 if d==1 else 1
            if len(eligible_ids)<q:raise ValueError("Grupo sin candidatos suficientes al ascenso")
            up.extend(eligible_ids[:q])
        extra=[st.team_id for st in sorted([st for table in lower.values() for st in table],key=rankkey) if eligible(st,d) and st.team_id not in up]
        up+=extra[:len(down)-len(up)]
        if len(up)!=len(down):raise ValueError("Ascensos compensatorios insuficientes")
        for i in up:dest[i]=d
        if d==1 and gender=="M":
            challengers=[st.team for st in lower[1] if eligible(st,1)][:3]
            protect=upper[1][-3].team
            if len(challengers)==3:
                third,fourth,fifth=challengers
                divs={t.id:2 for t in challengers}
                x=knockout(session,runner,ss[2],fourth,fifth,"Promoción: 4.º contra 5.º",0,datetime(year,11,1),divs,False,MatchRound.PLAYOFF_ROUND)
                x=knockout(session,runner,ss[2],third,x,"Promoción: 3.º contra ganador",0,datetime(year,11,8),divs,False,MatchRound.PLAYOFF_ROUND)
                if play_two(session,runner,ss[1],protect,x,"Promoción A/B",14)==x:
                    dest[protect.id]=2;dest[x.id]=1
    changes=[];last=max(sizes)
    for i in [i for i in dest if forced(i,dest[i])]:
        if i in dest:
            if dest[i]!=last:raise ValueError("Conflicto de filiación fuera del último nivel")
            old=teams[i];new=replace_dissolved_reserve(session,old,year+1,last)
            dest[new.id]=last;original[new.id]=last;teams[new.id]=new;previous[new.id]=previous[i]
            changes.extend([{"team":old.name,"from":last,"to":None,"type":"dissolved","replacement":new.name},{"team":new.name,"from":None,"to":last,"type":"admitted","replaces":old.name}])
            del dest[i];del teams[i]
    if any(forced(i,d) for i,d in dest.items()):raise ValueError("Filiación incorrecta")
    for d,(ng,cap) in sizes.items():
        members=[teams[i] for i in dest if dest[i]==d]
        if len(members)!=ng*cap:raise ValueError("Cupos incorrectos")
        s=new_season(session,cs[d],year+1)
        for gr,group in assign_kalos(members,gender,d,previous).items():
            for t in group:session.add(TeamSeason(team=t,season=s,group_number=gr,is_promoted=d<original[t.id],is_relegated=d>original[t.id]))
        session.flush();fixtures(session,s,gender,d,"KAL")
    nxt=seasons(session,year+1,gender,"KAL")
    for key in ("cup",*KEYS):nxt[key]=new_season(session,cs[key],year+1)
    enroll_cup(session,nxt["cup"],{d:nxt[d] for d in sizes});enroll_territorial(session,nxt,gender)
    moves=[{"team":teams[i].name,"from":original[i],"to":d} for i,d in dest.items() if d!=original[i]]
    from club_management import process_offseason
    process_offseason(session,"KAL",gender,year)
    session.commit();return moves+changes

def simulate_kalos_cups(session,year,gender):
    ss=seasons(session,year,gender,"KAL")
    runner=LeagueRunner(session)
    for key in ("cup",*KEYS):
        s=ss[key]
        if s.is_finished:continue
        if session.query(Match).filter_by(season_id=s.id).count():raise ValueError("Copa incompleta")
        members=league_members(session,s);divs={ts.team_id:ts.group_number for ts in members}
        entrants=[ts.team for ts in members];territorial=key!="cup"
        def reduce_round(active,target,step,label,bracket=0,neutral=False,venue=None):
            active=list(active);random.shuffle(active)
            # Lower-level sides contest the earliest prelims; ties at equal level are random.
            if label.startswith("Preliminar"):active.sort(key=lambda t:divs[t.id],reverse=True)
            count=len(active)-target
            assert 0<=count<=len(active)//2
            rest=active[2*count:]
            for i in range(0,2*count,2):
                rest.append(knockout(session,runner,s,active[i],active[i+1],f"{step:02}|{label}"+(f"|Sede: {venue}" if venue else ""),bracket,
                          datetime(year,2,4)+timedelta(days=21*step+(7 if territorial else 0)),divs,neutral))
            return rest
        if not territorial:
            direct=[t for t in entrants if divs[t.id]<=2]
            pools=[[t for t in entrants if divs[t.id]>2 and macro(t)==i] for i in range(3)]
            total=sum(map(len,pools));target=(128 if gender=="M" else 32)-len(direct)
            if total<target:raise ValueError("Participantes insuficientes")
            # Largest-remainder distribution, capped by actual teams, min one per nonempty region.
            raw=[len(p)*target/total for p in pools]
            q=[max(1,int(v)) if p else 0 for p,v in zip(pools,raw)]
            while sum(q)<target:
                i=max((i for i in range(3) if q[i]<len(pools[i])),key=lambda i:raw[i]-q[i]);q[i]+=1
            while sum(q)>target:
                i=max((i for i in range(3) if q[i]>1),key=lambda i:q[i]-raw[i]);q[i]-=1
            qualifiers=[];step=0
            for i,pool in enumerate(pools):
                r=0
                while len(pool)>q[i]:
                    pool=reduce_round(pool,max(q[i],(len(pool)+1)//2),r,f"Preliminar {MACROS[i]} {r+1}");r+=1
                qualifiers+=pool;step=max(step,r)
            active=direct+qualifiers
            final_venue="Illumis" if gender=="M" else "Batisques"
        else:
            active=entrants;step=0
            venues=(("Illumis","Neuvartault","Fort-Vanitas"),("Yantreizh","Relifac-le-Haut","Port Tempères"),("Flusselles","Batisques","Romant-sous-Bois"))
            final_venue=venues[KEYS.index(key)][year%3]
        while len(active)>1:
            n=len(active);p=2**int(math.log2(n));target=n//2 if p==n else p
            label={128:"Ronda de 128",64:"Ronda de 64",32:"Ronda de 32",16:"Octavos",8:"Cuartos",4:"Semifinales",2:"Final"}.get(n,"Preliminar")
            active=reduce_round(active,target,step,label,n if p==n else 0,neutral=n<=4,venue=final_venue if n==2 else None);step+=1
        s.is_finished=True
    session.commit()

def supercup_kalos(session,year,gender):
    prev=seasons(session,year-1,gender,"KAL")
    if not prev.get(1) or not prev[1].is_finished or not prev.get("cup") or not prev["cup"].is_finished:raise ValueError("Termina la liga y Copa del año anterior")
    comp=competitions(session,gender,"KAL")["supercopa"]
    exists=session.query(Season).filter_by(competition_id=comp.id,name=str(year)).first()
    if exists:return exists
    table=standings_groups(session,prev[1])[1];champ=table[0].team
    rival=winner(session.query(Match).filter_by(season_id=prev["cup"].id,round=MatchRound.FINAL).one())
    if champ.id==rival.id:rival=table[1].team
    s=new_season(session,comp,year);session.add_all([TeamSeason(season=s,team=t) for t in (champ,rival)])
    venue=["Illumis","Batisques","Yantreizh","Flusselles"][year%4]
    knockout(session,LeagueRunner(session),s,champ,rival,f"Supercopa|Final|Sede: {venue}",2,datetime(year,1,10),{champ.id:1,rival.id:1},True)
    s.is_finished=True;session.commit();return s
