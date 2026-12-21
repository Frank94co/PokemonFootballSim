"""Motor internacional reproducible, independiente de las tablas domésticas.
Los identificadores de los clubes y jugadores provienen de la BD regional.
"""
from collections import defaultdict
from datetime import date,timedelta
import math,random

REGIONS={"PAL":"Paldea","GAL":"Galar","KAL":"Kalos","JHT":"Johto","TES":"Teselia","KNT":"Kanto","SIN":"Sinnoh","HON":"Hoenn","ALO":"Alola"}
BASE={"M":{"PAL":99,"GAL":98,"KAL":90,"JHT":87,"TES":86,"KNT":84,"SIN":81,"HON":77,"ALO":48},
      "F":{"TES":99,"PAL":98,"KAL":92,"GAL":87,"KNT":80,"JHT":76,"SIN":74,"HON":70,"ALO":51}}
NATIONS={"M":[["PAL","GAL","KAL"],["JHT","TES","KNT"],["SIN","HON","ALO"]],
         "F":[["PAL","TES","KAL"],["GAL","KNT","JHT"],["SIN","HON","ALO"]]}
# Definidos por ranking de federaciones, no por población.
SLOTS={"M":[(5,4,3),(5,4,3),(4,4,3),(4,4,3),(4,4,4),(3,3,4),(3,3,4),(2,3,4),(2,3,4)],
       "F":[(4,3),(4,3),(4,3),(3,3),(3,3),(3,3),(1,2),(1,2),(1,2)]}
KEYS={"M":["CL","IL","CO"],"F":["CL","IL"]}
LABELS={"CL":"Champions League","IL":"International League","CO":"Conference League","SC":"Supercopa Mundial","WC":"Copa Mundial","NL":"Liga de Naciones"}
WEIGHTS={"CL":1.5,"IL":1.0,"CO":.75}
HISTORY={"M":{"CL":{"Real CD Meseta":15},"IL":{"CD Scovillain":7},"CO":{"Wyndon Rangers FC":3,"Sirfetch'd Albion FC":2,"Motostoke Railway FC":2,"Hulbury United FC":1},
              "WC":{"KNT":6,"GAL":4,"PAL":4,"JHT":2,"KAL":2,"TES":1,"SIN":1}},
         "F":{"CL":{"Olympique de Batisques Féminines":9},"IL":{"Unión Femenina de Fayenza":5},
              "WC":{"TES":4,"PAL":2,"GAL":1,"KAL":1,"KNT":1}}}
VENUES=["Estadio de Meseta","Estadio de Puntera","Estadio de Luminalia","Estadio de Porcelana","Estadio de Azulona","Estadio de Ciudad Trigal","Estadio de Jubileo","Estadio de Férrica","Estadio Manalo"]
def slot_table(g,coeff):
    order=sorted(REGIONS,key=lambda c:(-coeff[c],list(REGIONS).index(c)))
    return {c:dict(zip(KEYS[g],slot)) for c,slot in zip(order,SLOTS[g])}

def coefficients(g,year,previous):
    """Últimas 5 campañas. Semilla inicial repartida entre huecos anteriores a la primera edición."""
    records={int(p["year"]):p for p in previous if p["year"]<year}
    first=min(records,default=year)
    return {c:round(sum(records[y]["contribution"].get(c,0) if y in records else BASE[g][c]/5 if y<first else 0
                        for y in range(year-5,year)),3) for c in REGIONS}
def club_ranking(previous):
    points=defaultdict(float)
    for p in previous[-5:]:
        for tr in p["tournaments"].values():
            for k,v in tr.get("club_points",{}).items():points[int(k)]+=v
    return points

def qualify(g,slots,domestic,holders,seedpoints,regions=None,allow_short=False):
    """domestic[c]={ranked:[snapshots],cup: snapshot, season:string}; 3/2 listas disjuntas.
    Campeones vigentes (si aún activos) ocupan plaza de su federación.
    """
    output={k:[] for k in KEYS[g]}
    for c in (REGIONS if regions is None else regions):
        entry=domestic[c];ranked=entry["ranked"];cup=entry["cup"];used=set()
        byid={t["id"]:t for t in ranked}
        if cup:byid[cup["id"]]=cup
        byid.update({t["id"]:t for t in entry.get("eligible",[])})
        held={}
        for current,target in [("CL","CL"),("IL","CL"),("CO","IL")]:
            t=holders.get(current)
            if target in output and t and t["region"]==c and t["id"] in byid:
                held.setdefault(target,[]).append(byid[t["id"]])
        # Reservar plazas del campeón de Conference para IL antes de escoger clubes por liga.
        reserved={t["id"] for t in held.get("IL",[])}
        league_count=0
        cap=entry.get("league_cap")
        for k in KEYS[g]:
            q=slots[c][k];chosen=[]
            def take(t,reason):
                nonlocal league_count
                if reason=="Clasificación liguera" and cap is not None and league_count>=cap:return
                if t and t["id"] not in used and len(chosen)<q:
                    x=dict(t,qualification=reason,domestic_season=entry["season"])
                    x["seed"]=round(seedpoints.get(t["id"],0)+ (t["attack"]+t["defense"])/20,3)
                    chosen.append(x);used.add(t["id"])
                    if reason=="Clasificación liguera":league_count+=1
            for t in held.get(k,[]):take(t,"Campeón internacional vigente")
            if k=="IL":take(cup,"Campeón de copa regional")
            for t in ranked:
                if k=="CL" and t["id"] in reserved:continue
                take(t,"Clasificación liguera")
            if len(chosen)!=q and not allow_short:raise ValueError(f"{REGIONS[c]}: faltan clubes elegibles para {LABELS[k]} ({len(chosen)}/{q})")
            output[k].extend(chosen)
    return output

def draw_groups(entrants,rng):
    n=len(entrants)//4
    if len(entrants)%4 or any(sum(x["region"]==c for x in entrants)>n for c in REGIONS):raise ValueError("Sorteo de grupos imposible")
    # Bombos exactos: backtracking por grupo, selección aleatoria de candidatos viables.
    pots=[sorted(entrants,key=lambda t:(-t["seed"],t["id"]))[i*n:(i+1)*n] for i in range(4)]
    groups=[[] for _ in range(n)]
    for _ in range(200):
        groups=[[] for _ in range(n)]
        valid=True
        for pot in pots:
            rng.shuffle(pot)
            def place(todo,free):
                if not todo:return True
                t=min(todo,key=lambda x:sum(x["region"] not in {a["region"] for a in groups[i]} for i in free))
                options=[i for i in free if t["region"] not in {a["region"] for a in groups[i]}];rng.shuffle(options)
                for i in options:
                    groups[i].append(t)
                    if place([x for x in todo if x["id"]!=t["id"]],[j for j in free if j!=i]):return True
                    groups[i].pop()
                return False
            if not place(pot,list(range(n))):valid=False;break
        if valid:return {chr(65+i):v for i,v in enumerate(groups)}
    raise ValueError("No se encontró sorteo válido con los bombos fijados")

def poisson(lam,rng):
    k=0;p=1;stop=math.exp(-lam)
    while p>stop:k+=1;p*=rng.random()
    return k-1

def match(a,b,rng,stage,day,neutral=False,group=None,leg=None):
    # Rating continuo, sin marcador programado ni alteración del plantel doméstico.
    x=max(.17,min(6,1.35*math.exp(.038*(a["attack"]-b["defense"]))*(1 if neutral else 1.14)))
    y=max(.17,min(6,1.35*math.exp(.038*(b["attack"]-a["defense"]))))
    return {"home":a["id"],"away":b["id"],"home_score":poisson(x,rng),"away_score":poisson(y,rng),"stage":stage,"date":day.isoformat(),"neutral":neutral,"group":group,"leg":leg}
def penalties(a,b,rng):
    x=sum(rng.random()<.75 for _ in range(5));y=sum(rng.random()<.75 for _ in range(5))
    while x==y:x+=rng.random()<.75;y+=rng.random()<.75
    return [x,y]
def decide(m,a,b,rng):
    h,v=m["home_score"],m["away_score"]
    if h==v:
        m["penalties"]=penalties(a,b,rng);h,v=m["penalties"]
    m["winner"]=a["id"] if h>v else b["id"];return a if h>v else b

def round_robin(teams):
    t=list(teams)
    if len(t)%2:t.append(None)
    for _ in range(len(t)-1):
        yield [(t[i],t[-i-1]) for i in range(len(t)//2) if t[i] is not None and t[-i-1] is not None]
        t=[t[0],t[-1],*t[1:-1]]

def standings(teams,matches):
    rows={t["id"]:{"id":t["id"],"played":0,"won":0,"drawn":0,"lost":0,"gf":0,"ga":0,"points":0} for t in teams}
    for m in matches:
        h,a=rows[m["home"]],rows[m["away"]];x,y=m["home_score"],m["away_score"]
        for t,g,z in [(h,x,y),(a,y,x)]:
            t["played"]+=1;t["gf"]+=g;t["ga"]+=z;t["points"]+=3 if g>z else 1 if g==z else 0;t["won"]+=int(g>z);t["drawn"]+=int(g==z);t["lost"]+=int(g<z)
    for t in rows.values():t["gd"]=t["gf"]-t["ga"]
    return sorted(rows.values(),key=lambda t:(-t["points"],-t["gd"],-t["gf"],str(t["id"])))
def group_phase(groups,rng,start,interval=14,legs=2,neutral=False):
    matches=[];tables={}
    for g,ts in groups.items():
        rr=list(round_robin(ts))
        for l in range(legs):
            for i,pairs in enumerate(rr):
                for a,b in pairs:
                    if l:a,b=b,a
                    matches.append(match(a,b,rng,"Grupos",start+timedelta(days=interval*(i+l*len(rr))),neutral,g))
        tables[g]=standings(ts,[m for m in matches if m["group"]==g])
    return matches,tables

def round16(groups,tables,rng):
    top=[];second=[];third=[];byid={t["id"]:t for v in groups.values() for t in v}
    groupof={t["id"]:g for g,v in groups.items() for t in v}
    for g,table in tables.items():
        top.append(byid[table[0]["id"]]);second.append(byid[table[1]["id"]]);third.append(table[2])
    if len(top)==6:
        third=sorted(third,key=lambda t:(-t["points"],-t["gd"],-t["gf"],str(t["id"])))[:4]
        # Six group winners plus best two runners-up seed the draw.
        seconds=sorted([tables[g][1] for g in tables],key=lambda t:(-t["points"],-t["gd"],-t["gf"],str(t["id"])))
        top.extend(byid[t["id"]] for t in seconds[:2]);second=[byid[t["id"]] for t in seconds[2:]]+[byid[t["id"]] for t in third]
    def search(todo,other,avoid):
        if not todo:return []
        opt=lambda a:[b for b in other if groupof[a["id"]]!=groupof[b["id"]] and (not avoid or a["region"]!=b["region"])]
        a=min(todo,key=lambda a:len(opt(a)));options=opt(a);rng.shuffle(options)
        for b in options:
            z=search([x for x in todo if x["id"]!=a["id"]],[x for x in other if x["id"]!=b["id"]],avoid)
            if z is not None:return [(a,b)]+z
        return None
    pairs=search(top,second,True)
    if pairs is None:pairs=search(top,second,False)
    if pairs is None:raise ValueError("No se pudo completar sorteo de octavos")
    return pairs
def knockout(pairs,rng,stage,day,two=True,venue=None):
    ms=[];winners=[]
    for high,low in pairs:
        if two:
            a=match(low,high,rng,stage,day,leg=1);b=match(high,low,rng,stage,day+timedelta(days=7),leg=2)
            h=a["away_score"]+b["home_score"];v=a["home_score"]+b["away_score"];b["aggregate"]=[h,v]
            if h==v:b["penalties"]=penalties(high,low,rng);h,v=b["penalties"]
            w=high if h>v else low;b["winner"]=w["id"];ms.extend([a,b])
        else:
            a=match(high,low,rng,stage,day,neutral=True);a["venue"]=venue;w=decide(a,high,low,rng);ms.append(a)
        winners.append(w)
    return ms,winners

def play_club(key,entrants,year,rng):
    groups=draw_groups(entrants,rng);matches,tables=group_phase(groups,rng,date(year,9,8),14)
    pairs=round16(groups,tables,rng);bonus=defaultdict(float)
    for a,b in pairs:bonus[a["id"]]+=4;bonus[b["id"]]+=4
    # Distintos días para las competiciones; la inscripción es exclusiva.
    offset={"CL":0,"IL":1,"CO":2}[key]
    # Cambiar el día de cada partido de grupos por competición.
    for m in matches:m["date"]=(date.fromisoformat(m["date"])+timedelta(days=offset)).isoformat()
    for stage,month,day,bn in [("Octavos",2,9,2),("Cuartos",3,9,2),("Semifinales",4,6,2)]:
        ms,winners=knockout(pairs,rng,stage,date(year+1,month,day)+timedelta(days=offset));matches.extend(ms)
        for w in winners:bonus[w["id"]]+=bn
        rng.shuffle(winners);pairs=list(zip(winners[::2],winners[1::2]))
    venue=VENUES[(year+offset)%len(VENUES)]
    ms,w=knockout(pairs,rng,"Final",date(year+1,5,19)+timedelta(days=offset),False,venue);matches.extend(ms);champion=w[0]["id"];bonus[champion]+=3
    # Puntos de partido por resultado en tiempo reglamentario, no por tanda.
    pts=defaultdict(float,bonus)
    for m in matches:
        h,a=m["home_score"],m["away_score"]
        if h>a:pts[m["home"]]+=2
        elif h<a:pts[m["away"]]+=2
        else:pts[m["home"]]+=1;pts[m["away"]]+=1
    return {"key":key,"entrants":entrants,"groups":{k:[x["id"] for x in ts] for k,ts in groups.items()},"tables":tables,"matches":matches,"champion":champion,"runner_up":ms[0]["away"] if ms[0]["home"]==champion else ms[0]["home"],"club_points":{str(k):round(v*WEIGHTS[key],3) for k,v in pts.items()}}

def supercup(previous,year,rng):
    ts=[]
    for k in ("CL","IL"):
        tr=previous["tournaments"][k];ts.append(next(t for t in tr["entrants"] if t["id"]==tr["champion"]))
    ms,w=knockout([(ts[0],ts[1])],rng,"Final",date(year,8,19),False,VENUES[year%len(VENUES)])
    return {"key":"SC","entrants":ts,"matches":ms,"champion":w[0]["id"]}

def qualification_slots(g,year,domestic,previous):
    coeff=coefficients(g,year,previous);slots=slot_table(g,coeff);last=previous[-1] if previous else None
    holders={}
    if last:
        for k,tr in last["tournaments"].items():
            if k in KEYS[g]:holders[k]=next(t for t in tr["entrants"] if t["id"]==tr["champion"])
    # Caso excepcional: misma federación con dos campeones de acceso CL y una plaza nominal.
    for c in REGIONS:
        demand=sum(t["region"]==c and t["id"] in {x["id"] for x in domestic[c].get("eligible",[])} for k,t in holders.items() if k in ("CL","IL"))
        while slots[c]["CL"]<demand:
            donors=[x for x in REGIONS if x!=c and slots[x]["CL"]>max(1,sum(t["region"]==x for k,t in holders.items() if k in ("CL","IL")))]
            if not donors:raise ValueError("No hay cupo CL que se pueda reasignar")
            donor=max(donors,key=lambda x:(slots[x]["CL"],-coeff[x]))
            slots[donor]["CL"]-=1;slots[c]["CL"]+=1
    # Move unfillable places to the strongest federation that can actually fill them.
    # Never change the total number of places or exceed one club per region per group.
    if all("ranked" in domestic[c] for c in REGIONS):
        seedpoints=club_ranking(previous)
        def deficits():
            q=qualify(g,slots,domestic,holders,seedpoints,allow_short=True)
            return [(c,k) for k in KEYS[g] for c in REGIONS
                    for _ in range(max(0,slots[c][k]-sum(t["region"]==c for t in q[k])))]
        missing=deficits()
        while missing:
            moved=False
            for donor,k in missing:
                maximum=sum(v[k] for v in slots.values())//4
                for receiver in sorted(REGIONS,key=lambda c:-coeff[c]):
                    if receiver==donor or slots[receiver][k]>=maximum:continue
                    slots[donor][k]-=1;slots[receiver][k]+=1
                    after=deficits()
                    if len(after)<len(missing):
                        missing=after;moved=True;break
                    slots[donor][k]+=1;slots[receiver][k]-=1
                if moved:break
            if not moved:raise ValueError("No hay federaciones con clubes de Primera suficientes para cubrir las plazas FIFP")
    return coeff,slots,holders

def simulate_clubs(g,year,domestic,previous,seed):
    coeff,slots,holders=qualification_slots(g,year,domestic,previous)
    last=previous[-1] if previous else None
    ranked=club_ranking(previous);qual=qualify(g,slots,domestic,holders,ranked);rng=random.Random(seed);tournaments={}
    counts=defaultdict(int);totals=defaultdict(float)
    for k in KEYS[g]:
        tr=play_club(k,qual[k],year,rng);tournaments[k]=tr
        for t in tr["entrants"]:counts[t["region"]]+=1;totals[t["region"]]+=tr["club_points"].get(str(t["id"]),0)
    if last:tournaments["SC"]=supercup(last,year,rng)
    return {"kind":"clubs","gender":g,"year":year,"seed":seed,"coefficients":coeff,"slots":slots,"domestic_seasons":{c:v["season"] for c,v in domestic.items()},"tournaments":tournaments,"contribution":{c:round(totals[c]/counts[c],3) for c in REGIONS}}

def simulate_worldcup(g,year,teams,seed):
    rng=random.Random(seed);pots=[teams[i:i+3] for i in range(0,9,3)]
    for p in pots:rng.shuffle(p)
    groups={chr(65+i):[p[i] for p in pots] for i in range(3)}
    matches,tables=group_phase(groups,rng,date(year,6,10),4,1,True)
    venue=VENUES[year%len(VENUES)]
    for m in matches:m["venue"]=venue
    best=sorted([t[1] for t in tables.values()],key=lambda t:(-t["points"],-t["gd"],-t["gf"],str(t["id"])))[0]["id"]
    byid={t["id"]:t for t in teams};winners=[t[0]["id"] for t in tables.values()]
    g_runner=next(k for k,t in tables.items() if t[1]["id"]==best)
    # Mejor segundo contra un campeón de otro grupo.
    other=[t[0]["id"] for k,t in tables.items() if k!=g_runner];rng.shuffle(other)
    a=other[0];remaining=[k for k in winners if k!=a]
    ms,w=knockout([(byid[a],byid[best]),(byid[remaining[0]],byid[remaining[1]])],rng,"Semifinal",date(year,6,25),False,venue);matches.extend(ms)
    ms,w=knockout([(w[0],w[1])],rng,"Final",date(year,6,30),False,venue);matches.extend(ms)
    return {"kind":"worldcup","gender":g,"year":year,"seed":seed,"tournaments":{"WC":{"key":"WC","entrants":teams,"groups":{k:[t["id"] for t in v] for k,v in groups.items()},"tables":tables,"matches":matches,"champion":w[0]["id"],"runner_up":ms[0]["away"] if ms[0]["home"]==w[0]["id"] else ms[0]["home"]}}}

def simulate_nations(g,year,teams,previous,seed):
    rng=random.Random(seed);byid={t["id"]:t for t in teams}
    leagues=previous["next_leagues"] if previous else NATIONS[g]
    groups={chr(65+i):[byid[c] for c in league] for i,league in enumerate(leagues)}
    matches,tables=group_phase(groups,rng,date(year,9,2),14,2)
    a,b,c=[list(x["id"] for x in tables[k]) for k in ("A","B","C")]
    nxt=[[a[0],a[1],b[0]],[a[2],b[1],c[0]],[b[2],c[1],c[2]]]
    return {"kind":"nations","gender":g,"year":year,"seed":seed,"next_leagues":nxt,"tournaments":{"NL":{"key":"NL","entrants":teams,"groups":{k:[t["id"] for t in ts] for k,ts in groups.items()},"tables":tables,"matches":matches,"champion":a[0]}}}

def national_ranking(g,editions):
    """Elo de selecciones: semilla contemporánea acordada y partidos efectivamente simulados.
    Tandas cuentan como empate. K=40 Mundial / 25 Liga de Naciones.
    """
    rating={c:1800-i*30 for i,c in enumerate(c for row in NATIONS[g] for c in row)}
    games=[]
    for p in editions:
        for k,t in p["tournaments"].items():
            if k not in ("WC","NL"):continue
            games.extend((m,k) for m in t["matches"])
    for m,k in sorted(games,key=lambda z:z[0]["date"]):
        a,b=m["home"],m["away"];adv=0 if m["neutral"] else 55
        expected=1/(1+10**((rating[b]-rating[a]-adv)/400))
        score=1 if m["home_score"]>m["away_score"] else 0 if m["home_score"]<m["away_score"] else .5
        delta=(40 if k=="WC" else 25)*(score-expected)
        rating[a]+=delta;rating[b]-=delta
    return [{"region":c,"name":REGIONS[c],"rating":round(v,2),"position":i+1} for i,(c,v) in enumerate(sorted(rating.items(),key=lambda x:-x[1]))]
