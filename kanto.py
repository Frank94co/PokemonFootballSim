"""Motor compartido de Kanto y Hoenn: catálogo, calendario, copas y movimientos."""
from __future__ import annotations
from collections import defaultdict
from datetime import datetime,timedelta
import json,random,math
from pathlib import Path
from models import *
from season_manager import _round_robin
from simulator import LeagueRunner
from seed_johto import make_team,make_players
from seed_femenino import make_players_f

from region_config import KANTO, HOENN, SINNOH, TESELIA, KALOS, GALAR, PALDEA, REGIONS
# Compatibility with the public Kanto interface and its regression tests.
SIZES=KANTO.sizes
TERRITORIES=KANTO.territories
DISTRICTS=KANTO.districts

def competitions(session,gender,region="KNT"):
    return {c.division if c.type==CompetitionType.LEAGUE else c.short_name if c.short_name and c.short_name.startswith("territorial:") else c.type.value:c
            for c in session.query(Competition).filter(Competition.country.has(code=region),Competition.gender==gender)}
def seasons(session,year,gender,region="KNT"):
    return {k:s for k,c in competitions(session,gender,region).items()
            if (s:=session.query(Season).filter_by(competition_id=c.id,name=str(year)).first())}
def new_season(session,comp,year):
    start,end=datetime(year,1,1),datetime(year,12,31)
    if comp.country.code=="PAL":start,end=datetime(year,8,1),datetime(year+1,6,30,23,59)
    s=Season(competition=comp,name=str(year),start_date=start,end_date=end)
    session.add(s);session.flush();return s
def league_members(session,s):
    return session.query(TeamSeason).filter_by(season_id=s.id).order_by(TeamSeason.id).all()
def kickoff(date,home,away):
    if home.country.code=="TES":
        return date.replace(hour=13 if "Ladrillo" in (home.city,away.city) else (date.hour or 19),minute=0)
    return date

def fixtures(session,s,gender,div,region="KNT"):
    groups=defaultdict(list)
    for ts in league_members(session,s): groups[ts.group_number].append(ts.team)
    n,size=REGIONS[region].sizes[gender][div]
    flexible=region=="SIN" and div==max(REGIONS[region].sizes[gender])
    if set(groups)!=set(range(1,n+1)) or any(len(g)<2 if flexible else len(g)!=size for g in groups.values()):
        raise ValueError(f"Grupos incorrectos en división {div}: {[(k,len(v)) for k,v in groups.items()]}")
    for g,teams in groups.items():
        start=datetime(int(s.name),1,7) if region=="GAL" else datetime(int(s.name),2,1)
        if region=="GAL":start+=timedelta(days=(5-start.weekday())%7)
        if region=="PAL":
            start=datetime(int(s.name),8 if div<=2 else 9,1)
            start+=timedelta(days=(5-start.weekday())%7)
        matches=_round_robin(teams,s,start,f"div{div}_grupo{g}",2)
        if region=="TES":
            for m in matches:m.scheduled_at=kickoff(m.scheduled_at,m.home_team,m.away_team)
        session.add_all(matches)
        session.add_all([Standing(season=s,team=t,position=None) for t in teams])
    session.flush()
def seed_kanto(session,year=2025,region="KNT"):
    config=REGIONS[region];sizes=config.sizes
    if session.query(Country).filter_by(code=region).first(): raise ValueError(f"{config.name} ya está inicializado")
    data=json.loads(Path(__file__).with_name(f"catalogo_{config.slug}.json").read_text(encoding="utf8"))["teams"]
    country=Country(code=region,name=config.name);session.add(country);session.flush()
    clubs={};teams={};ss={}
    for gender,divs in sizes.items():
        suf=" Femenina" if gender=="F" else ""
        for d in divs:
            name=f"Liga {config.name}{suf} — División {d}"
            if region=="PAL":
                from paldea import LEAGUE_NAMES
                name=LEAGUE_NAMES[gender][d-1]
            if region=="GAL":
                from galar import LEAGUE_NAMES
                name=LEAGUE_NAMES[gender][d-1]
            c=Competition(country=country,name=name,type=CompetitionType.LEAGUE,division=d,gender=gender)
            ss[gender,d]=new_season(session,c,year)
        for kind,name in [(CompetitionType.CUP,"Copa"),(CompetitionType.SUPERCOPA,"Supercopa")]:
            title=f"{name} de {config.name}{suf}"
            if region=="GAL":title=("Galar FA Cup" if kind==CompetitionType.CUP else "Galar Community Shield") if gender=="M" else ("Women's FA Cup" if kind==CompetitionType.CUP else "Women's Community Shield")
            c=Competition(country=country,name=title,type=kind,division=None,gender=gender)
            session.add(c);session.flush()
            if kind==CompetitionType.CUP: ss[gender,"cup"]=new_season(session,c,year)
        if region=="KAL":
            from kalos import create_territorial
            ss.update({(gender,key):value for key,value in create_territorial(session,country,gender,year).items()})
        if region=="PAL":
            from paldea import create_extra,KEY
            ss[gender,KEY]=create_extra(session,country,gender,year)
        if region=="GAL":
            from galar import create_extra_cups
            ss.update({(gender,key):value for key,value in create_extra_cups(session,country,gender,year).items()})
    for r in data:
        cid=r["institution_id"]
        if cid not in clubs:
            club=Club(country_id=country.id,catalog_key=cid,name=r["institution_name"],city=r["city"])
            if r.get("predecessor"):
                old_club=Club(country_id=country.id,name=r["predecessor"],city=r["city"],is_active=False,last_division=2 if region in ("TES","PAL") else None,status_note="Desaparecido por deudas antes del inicio de la simulación" if region in ("TES","PAL") else "Entidad anterior desaparecida; causa y última división no especificadas")
                session.add(old_club);club.predecessor=old_club
            if r.get("history"):club.status_note=r["history"]
            session.add(club);clubs[cid]=club
        t=make_team(r["name"],r["division"],country,{"P":"S"}.get(r["size"],r["size"]))
        t.club=clubs[cid];t.catalog_key=r["team_id"];t.city=r["city"];t.territory=r["territory"];t.size=r["size"];t.gender=r["gender"]
        if r.get("stadium"):t.stadium=r["stadium"]
        if r.get("initial_attack") is not None:t.attack=r["initial_attack"]
        if r.get("initial_defense") is not None:t.defense=r["initial_defense"]
        session.add(t);teams[r["team_id"]]=t
        players=make_players(t,r["division"]) if t.gender=="M" else make_players_f(t)
        # Female players scale with division and club size, rather than sharing the same base.
        if t.gender=="F":
            delta=(t.attack-75)*.65
            for p in players:
                for a in ("overall","pace","shooting","passing","defending"):
                    setattr(p,a,max(1,min(99,getattr(p,a)+delta)))
        if region=="PAL" and t.gender=="M":
            from seed_johto import DIVISION_RATINGS
            delta=(t.attack-DIVISION_RATINGS[r["division"]][0])*.65
            for p in players:
                for a in ("overall","pace","shooting","passing","defending"):
                    setattr(p,a,max(1,min(99,getattr(p,a)+delta)))
        if r.get("project")=="ambicioso_ascenso" and region!="KAL":
            # An ambitious initial squad, without scripted victories or promotions.
            for p in players:
                for a in ("overall","pace","shooting","passing","defending"):
                    setattr(p,a,max(1,min(99,getattr(p,a)+10)))
        session.add_all(players)
        session.add(TeamSeason(team=t,season=ss[r["gender"],r["division"]],group_number=r["group"],side=r.get("side")))
    for r in data:
        if p:=r["parent_team_id"]: teams[r["team_id"]].parent_team=teams[p]
    session.flush()
    for gender,divs in sizes.items():
        for d in divs: fixtures(session,ss[gender,d],gender,d,region)
        enroll_cup(session,ss[gender,"cup"],{d:ss[gender,d] for d in divs})
        if region=="KAL":
            from kalos import enroll_territorial
            enroll_territorial(session,{k:s for (g,k),s in ss.items() if g==gender},gender)
        if region=="PAL":
            from paldea import enroll_extra
            enroll_extra(session,{k:s for (g,k),s in ss.items() if g==gender},gender)
        if region=="GAL":
            from galar import enroll_extra
            enroll_extra(session,{k:s for (g,k),s in ss.items() if g==gender},gender)
    session.commit()
    return {"teams":len(teams),"clubs":len(clubs)}
def enroll_cup(session,cup,league_seasons):
    for d,s in league_seasons.items():
        for ts in league_members(session,s):
            if ts.team.parent_team_id is None: session.add(TeamSeason(season=cup,team=ts.team,group_number=d))
    session.flush()
def standings_groups(session,s):
    memberships=league_members(session,s)
    idx={x.team_id:x for x in session.query(Standing).filter_by(season_id=s.id)}
    groups=defaultdict(list)
    for ts in memberships: groups[ts.group_number].append(idx[ts.team_id])
    return {g:sorted(st,key=rankkey) for g,st in sorted(groups.items())}
def rankkey(st): return (-st.points,-st.goal_diff,-st.goals_for,st.team_id)

def penalties(home,away):
    h=a=0
    for _ in range(5):
        h+=random.random()<.70+.0015*home.attack;a+=random.random()<.70+.0015*away.attack
    while h==a:
        h+=random.random()<.70+.0015*home.attack;a+=random.random()<.70+.0015*away.attack
    return h,a

def knockout(session,runner,s,a,b,stage,n,date,divisions,neutral=False,round_override=None):
    # Lower-tier club hosts except neutral final.
    if not neutral and divisions[a.id]<divisions[b.id]:a,b=b,a
    m=Match(season=s,home_team=a,away_team=b,round=round_override or {128:MatchRound.ROUND_OF_128,64:MatchRound.ROUND_OF_64,32:MatchRound.ROUND_OF_32,
       16:MatchRound.ROUND_OF_16,8:MatchRound.QUARTERFINAL,4:MatchRound.SEMIFINAL,2:MatchRound.FINAL}.get(n,MatchRound.REGULAR),
       status=MatchStatus.SCHEDULED,scheduled_at=kickoff(date,a,b),notes=stage+("|neutral|" if neutral else ""))
    session.add(m);session.flush()
    runner.simulate_match(m)
    # 30-minute extra time approximated with a one-goal chance; record distinct extra-time events.
    if m.home_score==m.away_score:
        for t,attr in [(a,"home_score"),(b,"away_score")]:
            if random.random()<.10+.003*t.attack:
                setattr(m,attr,getattr(m,attr)+1)
                p=random.choice([p for p in t.players if p.is_active and p.position!="GK"])
                session.add(MatchEvent(match=m,team_id=t.id,player_id=p.id,type=EventType.GOAL,minute=random.randint(91,120),extra_time=True))
        if m.home_score==m.away_score:
            h,k=penalties(a,b);m.notes+=f"|pen|{h}-{k}|"
            return a if h>k else b
    return a if m.home_score>m.away_score else b

def simulate_cup(session,year,gender,region="KNT"):
    if region=="PAL":
        from paldea import simulate_paldea_cups
        return simulate_paldea_cups(session,year,gender)
    if region=="GAL":
        from galar import simulate_galar_cups
        return simulate_galar_cups(session,year,gender)
    if region=="KAL":
        from kalos import simulate_kalos_cups
        return simulate_kalos_cups(session,year,gender)
    ss=seasons(session,year,gender,region);s=ss.get("cup")
    if s is None: raise ValueError("Copa inexistente")
    if s.is_finished:return
    if session.query(Match).filter_by(season_id=s.id).count(): raise ValueError("Copa incompleta: revisar transacción.")
    members=league_members(session,s);divs={ts.team_id:ts.group_number for ts in members}
    runner=LeagueRunner(session);all_teams=[ts.team for ts in members]
    direct=[t for t in all_teams if (gender=="M" or region=="TES") and divs[t.id]<=2]
    active=[t for t in all_teams if t not in direct]
    target=(128 if region in ("SIN","TES") else 64)-len(direct) if direct else 32
    step=0
    def play_to(active,target_count,label,n=0,neutral=False):
        nonlocal step
        active=list(active);random.shuffle(active);n_matches=len(active)-target_count
        if n_matches<0 or 2*n_matches>len(active):raise ValueError("Cuadro de copa inválido")
        # Preliminary slots drawn from lowest tiers first; rest receive a bye.
        if label=="Preliminar": active.sort(key=lambda t:divs[t.id],reverse=True)
        winners=active[2*n_matches:]
        for i in range(0,2*n_matches,2):
            winners.append(knockout(session,runner,s,active[i],active[i+1],f"{step:02}|{label}",n,datetime(year,1,20)+timedelta(days=24*step),divs,neutral))
        step+=1
        return winners
    # Reduce non-seeded teams to a bracket with enough places for the late entrants.
    if len(active)>target:
        p=2**int(math.log2(len(active)))
        if p>=target and p<len(active):active=play_to(active,p,"Preliminar")
        i=1
        while len(active)>target:
            next_count=max(target,(len(active)+1)//2)
            active=play_to(active,next_count,f"Clasificatoria {i}");i+=1
    active+=direct
    # Generic safety if future admissions change number of eligible teams.
    while len(active)>1:
        n=len(active);nearest=2**int(math.log2(n))
        target_count=n//2 if n==nearest else nearest
        label={128:"Ronda de 128",64:"Ronda de 64",32:"Ronda de 32",16:"Octavos",8:"Cuartos",4:"Semifinales",2:"Final"}.get(n,"Ronda adicional")
        active=play_to(active,target_count,label,n,neutral=n==2)
    s.is_finished=True;session.commit()
def play_two(session,runner,s,high,low,label,day):
    # Better seed hosts the return match. Penalties for aggregate tie.
    results=[]
    for i,(home,away) in enumerate([(low,high),(high,low)]):
        m=Match(season=s,home_team=home,away_team=away,round=MatchRound.PLAYOFF_ROUND,status=MatchStatus.SCHEDULED,
                scheduled_at=kickoff(datetime(int(s.name),11,1)+timedelta(days=day+7*i),home,away),notes=label,is_second_leg=bool(i))
        if i:m.first_leg=results[0]
        session.add(m);session.flush();runner.simulate_match(m);results.append(m)
    a=results[0].away_score+results[1].home_score;b=results[0].home_score+results[1].away_score
    if a==b:
        hp,ap=penalties(high,low);results[1].notes+=f"|pen|{hp}-{ap}|";return high if hp>ap else low
    return high if a>b else low

def triangle(session,runner,s,teams):
    """Neutral round robin; points, GD, GF, then prior league seed."""
    from itertools import combinations
    stats={t.id:[0,0,0] for t in teams}
    for i,(a,b) in enumerate(combinations(teams,2)):
        m=Match(season=s,home_team=a,away_team=b,round=MatchRound.PLAYOFF_ROUND,
                status=MatchStatus.SCHEDULED,scheduled_at=datetime(int(s.name),11,4)+timedelta(days=5*i),
                notes="Triangular de ascenso|neutral|")
        session.add(m);session.flush();runner.simulate_match(m)
        h,v=m.home_score,m.away_score
        stats[a.id][0]+=3 if h>v else 1 if h==v else 0
        stats[b.id][0]+=3 if v>h else 1 if h==v else 0
        stats[a.id][1]+=h-v;stats[b.id][1]+=v-h
        stats[a.id][2]+=h;stats[b.id][2]+=v
    return max(teams,key=lambda t:(*stats[t.id],-teams.index(t)))

def assign_groups(teams,gender,div,previous,region="KNT"):
    config=REGIONS[region];ng,cap=config.sizes[gender][div]
    if region=="TES":
        from teselia import assign_teselia
        return assign_teselia(teams,gender,div,previous)
    groups={i:[] for i in range(1,ng+1)}
    if ng==1:return {1:teams}
    def prefer(t):
        terr=config.territories.index(t.territory)
        if div==3:
            return [terr//2+1] if region=="HON" else [1 if terr<2 else 2]
        if div==4:return [terr+1]
        width=config.regional_width
        indices=[i for i in range(terr*width,terr*width+width) if t.city in config.districts[i]]
        if div==5:
            if width==3:
                gs=[terr*2+1+(i%3==2) for i in indices]
                if any(i%3==1 for i in indices):gs.extend([terr*2+1,terr*2+2])
            else:gs=[i//2+1 for i in indices]
            return gs+[terr*2+1,terr*2+2]
        return [i+1 for i in indices]+list(range(terr*width+1,terr*width+width+1))
    # Specific districts first (especially Archi7), then balance capacity.
    for t in sorted(teams,key=lambda t:(len(set(prefer(t))),t.id)):
        pref=list(dict.fromkeys(prefer(t)));old=previous.get(t.id)
        if old in pref:pref.remove(old);pref.insert(0,old)
        fallback=sorted(groups,key=lambda g:(min(abs(g-p) for p in pref),len(groups[g]),g))
        g=next(g for g in pref+fallback if len(groups[g])<cap)
        groups[g].append(t)
    return groups

def replace_dissolved_reserve(session,old,year,division=6):
    """Retire the reserve, preserving historical teams, results and player events.
    Admit an independent small club in the same city and territory.
    Players become free agents; historic MatchEvent.team_id is unchanged.
    """
    if old.parent_team_id is None or not old.is_active:
        raise ValueError("La sustitución exige un filial activo.")
    # A name is generated once and stored, never regenerated when loading history.
    used={n.casefold() for (n,) in session.query(Team.name).filter_by(country_id=old.country_id,gender=old.gender)}
    bases=[f"CD Horizonte de {old.city}",f"Unión Deportiva {old.city}",f"Atlético Aurora de {old.city}",
           f"Recreativo {old.city}",f"Cultural {old.city}"]
    if old.country.code=="KAL":
        from kalos import city_fr
        bases=[f"{prefix} {city_fr(old.city)}" for prefix in ("US Avenir","AS Espérance","FC Renaissance","Stade Horizon","JS Nouvelle")]
    if old.gender=="F":bases=[n+(" Féminines" if old.country.code=="KAL" else " Femenino") for n in bases]
    name=next((n for n in bases if n.casefold() not in used),None)
    if name is None:
        serial=1
        while f"CD {old.city} {year} ({serial})".casefold() in used:serial+=1
        name=f"CD {old.city} {year} ({serial})"
    institution=Club(country_id=old.country_id,name=name,city=old.city,founded=year)
    t=make_team(name,division,old.country,size="S")
    t.club=institution;t.city=old.city;t.territory=old.territory;t.founded=year;t.size="P";t.gender=old.gender
    session.add(institution);session.add(t)
    # Keep the squad attached until accounting closes the contracts and releases
    # the players; process_offseason handles this atomically with enrollment.
    old.is_active=False
    players=make_players(t,division) if old.gender=="M" else make_players_f(t)
    session.add_all(players);session.flush()
    return t

def resolve(session,year,gender,region="KNT",puntaneva_side=None):
    if region=="PAL":
        from paldea import resolve_paldea
        return resolve_paldea(session,year,gender)
    if region=="GAL":
        from galar import resolve_galar
        return resolve_galar(session,year,gender)
    if region=="KAL":
        from kalos import resolve_kalos
        return resolve_kalos(session,year,gender)
    if region=="TES":
        from teselia import resolve_teselia
        return resolve_teselia(session,year,gender)
    if region=="SIN":
        from sinnoh import resolve_sinnoh
        return resolve_sinnoh(session,year,gender,puntaneva_side)
    sizes=REGIONS[region].sizes
    ss=seasons(session,year,gender,region);cs=competitions(session,gender,region)
    if any(isinstance(k,int) or k=="cup" for k in seasons(session,year+1,gender,region)):raise ValueError("La próxima temporada ya existe")
    if any(d not in ss or not ss[d].is_finished for d in sizes[gender]):raise ValueError("Termina todas las ligas antes del cierre")
    if "cup" not in ss or not ss["cup"].is_finished:raise ValueError("Termina la Copa antes del cierre")
    tables={d:standings_groups(session,ss[d]) for d in sizes[gender]}
    dest={st.team_id:d for d,groups in tables.items() for table in groups.values() for st in table}
    teams={st.team_id:st.team for groups in tables.values() for table in groups.values() for st in table}
    original=dest.copy();previous={ts.team_id:ts.group_number for d in tables for ts in league_members(session,ss[d])}
    runner=LeagueRunner(session)
    def can_up(t,d):
        return t.parent_team_id is None or dest[t.parent_team_id]<d
    def forced(t,d):return t.parent_team_id is not None and dest[t.parent_team_id]>=d
    def swap(a,b,d):dest[a.id]=d+1;dest[b.id]=d
    def eligible(st,d):return dest[st.team_id]==d+1 and can_up(st.team,d)
    for d in range(1,len(tables)):
        upper=tables[d];lower=tables[d+1]
        flats=sorted([st for table in upper.values() for st in table],key=rankkey)
        required=([2,3,6,12,18] if region=="HON" else [2,2,5,10,20])[d-1]
        if gender=="F":required=([2,3] if region=="HON" else [2,2])[d-1]
        # Direct relegation by group, then worst 14th in D3.
        candidates=[]
        if region=="HON" and gender=="M" and d==5:
            # One last-place team per group plus worst penultimate per territorial pair.
            candidates=[table[-1] for table in upper.values()]
            candidates.extend(max((upper[g][-2],upper[g+1][-2]),key=rankkey) for g in range(1,13,2))
        elif region=="KNT" and d==3 and gender=="M":
            candidates=[st for table in upper.values() for st in table[-2:]]+[max([table[-3] for table in upper.values()],key=rankkey)]
        elif region=="HON" and d==2:
            candidates=[st for table in upper.values() for st in table[-3:]]
        else:
            candidates=[st for table in upper.values() for st in table[-2:]]

        must=[st for st in flats if dest[st.team_id]==d and forced(st.team,d)]
        down=list(must)
        for st in candidates+list(reversed(flats)):
            if len(down)>=required:break
            if st not in down and dest[st.team_id]==d:down.append(st)
        # one champion from each lower group (or two from the single second division).
        down_ids={st.team_id for st in down}
        def direct_eligible(st):return eligible(st,d) and st.team.parent_team_id not in down_ids
        up=[]
        for table in lower.values():
            quota=2 if len(lower)==1 and required==2 else 1
            for st in [st for st in table if direct_eligible(st)][:quota]:up.append(st)
        for st in sorted([st for table in lower.values() for st in table],key=rankkey):
            if len(up)>=len(down):break
            if st not in up and direct_eligible(st):up.append(st)
        if len(up)<len(down):raise ValueError("No hay suficientes equipos elegibles para compensar ascensos y descensos")
        for a,b in zip(down,up):swap(a.team,b.team,d)
        if gender=="M" and d==1:
            c=[st.team for st in lower[1] if eligible(st,d)][:4]
            protect=next((st.team for st in reversed(upper[1]) if dest[st.team_id]==d and not forced(st.team,d)),None)
            if len(c)==4 and protect:
                x=play_two(session,runner,ss[d+1],c[0],c[3],"Semifinal de ascenso 1",0)
                y=play_two(session,runner,ss[d+1],c[1],c[2],"Semifinal de ascenso 2",0)
                # candidates ordered by league rank
                high,low=sorted([x,y],key=lambda t:c.index(t))
                challenger=play_two(session,runner,ss[d+1],high,low,"Final de ascenso",14)
                if challenger.parent_team_id!=protect.id and play_two(session,runner,ss[d],protect,challenger,"Promoción Primera/Segunda",28)==challenger:swap(protect,challenger,d)
        if gender=="M" and d==2:
            chal=[next((st for st in table if eligible(st,d)),None) for table in lower.values()]
            chal=sorted([st for st in chal if st],key=rankkey)
            protect=[st.team for st in reversed(upper[1]) if dest[st.team_id]==d and not forced(st.team,d)][:2]
            if region=="HON":
                if protect:
                    candidates=[st.team for st in chal if st.team.parent_team_id!=protect[0].id]
                    if len(candidates)>1:challenger=triangle(session,runner,ss[d+1],candidates)
                    else:challenger=candidates[0] if candidates else None
                    if challenger and play_two(session,runner,ss[d],protect[0],challenger,"Promoción Segunda/Tercera",28)==challenger:swap(protect[0],challenger,d)
            else:
                for i,(a,b) in enumerate(zip(protect,chal)):
                    if b.team.parent_team_id!=a.id and play_two(session,runner,ss[d],a,b.team,f"Promoción Segunda/Tercera {i+1}",28)==b.team:swap(a,b.team,d)
    # A reserve forced below the last tier disappears, never deleting its historical data.
    # The vacancy is immediately filled by an independent club in the same territory.
    changes=[]
    conflicts=[t for t in teams.values() if forced(t,dest[t.id])]
    for old in conflicts:
        if gender!="M" or dest[old.id]!=6:
            raise ValueError("Conflicto de filiación fuera de Sexta; cierre no guardado.")
        newcomer=replace_dissolved_reserve(session,old,year+1)
        dest.pop(old.id);teams.pop(old.id)
        dest[newcomer.id]=6;teams[newcomer.id]=newcomer
        original[newcomer.id]=6
        previous[newcomer.id]=previous.get(old.id)
        changes.extend([
            {"team":old.name,"from":6,"to":None,"type":"dissolved","replacement":newcomer.name},
            {"team":newcomer.name,"from":None,"to":6,"type":"admitted","replaces":old.name}
        ])
    if any(forced(t,dest[t.id]) for t in teams.values()):
        raise ValueError("Conflicto de filiación no resuelto.")
    for d,(ng,cap) in sizes[gender].items():
        members=[t for t in teams.values() if dest[t.id]==d]
        if len(members)!=ng*cap:raise ValueError("Cantidad de equipos alterada")
        new=new_season(session,cs[d],year+1)
        for g,group in assign_groups(members,gender,d,previous,region).items():
            for t in group:session.add(TeamSeason(team=t,season=new,group_number=g,is_promoted=dest[t.id]<original[t.id],is_relegated=dest[t.id]>original[t.id]))
        session.flush();fixtures(session,new,gender,d,region)
    nexts=seasons(session,year+1,gender,region)
    cup=new_season(session,cs["cup"],year+1);enroll_cup(session,cup,{d:s for d,s in nexts.items() if isinstance(d,int)})
    moves=[{"team":teams[i].name,"from":original[i],"to":d} for i,d in dest.items() if d!=original[i]]
    from club_management import process_offseason
    process_offseason(session,region,gender,year)
    session.commit();return moves+changes

def winner(m):
    if m.home_score is None:return None
    if m.home_score>m.away_score:return m.home_team
    if m.away_score>m.home_score:return m.away_team
    if "|pen|" in (m.notes or ""):
        a,b=map(int,m.notes.split("|pen|")[1].split("|")[0].split("-"))
        return m.home_team if a>b else m.away_team
    return None

def supercup(session,year,gender,region="KNT"):
    if region=="PAL":
        from paldea import supercup_paldea
        return supercup_paldea(session,year,gender)
    if region=="GAL":
        from galar import supercup_galar
        return supercup_galar(session,year,gender)
    if region=="KAL":
        from kalos import supercup_kalos
        return supercup_kalos(session,year,gender)
    if region=="TES":
        from teselia import supercup_teselia
        return supercup_teselia(session,year,gender)
    if region=="SIN":
        from sinnoh import supercup_sinnoh
        return supercup_sinnoh(session,year,gender)
    prev=seasons(session,year-1,gender,region)
    if not prev.get(1) or not prev[1].is_finished or not prev.get("cup") or not prev["cup"].is_finished:
        raise ValueError("Termina la liga y Copa del año anterior")
    champ=standings_groups(session,prev[1])[1][0].team
    final=session.query(Match).filter_by(season_id=prev["cup"].id,round=MatchRound.FINAL).one()
    rival=winner(final)
    if rival.id==champ.id:rival=final.away_team if final.home_team_id==champ.id else final.home_team
    comp=competitions(session,gender,region)["supercopa"]
    exists=session.query(Season).filter_by(competition_id=comp.id,name=str(year)).first()
    if exists:return exists
    s=new_season(session,comp,year)
    session.add_all([TeamSeason(season=s,team=t) for t in (champ,rival)])
    knockout(session,LeagueRunner(session),s,champ,rival,"Supercopa",2,datetime(year,1,10),{champ.id:1,rival.id:1},True)
    s.is_finished=True;session.commit();return s
