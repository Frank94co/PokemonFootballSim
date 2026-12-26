"""Organic expansion of Johto's women's federation, at season boundaries only."""
from datetime import datetime,timedelta
from collections import defaultdict
import random
from models import (Country,Club,Team,TeamSeason,Competition,CompetitionType,Season,
                    Standing,Match,MatchRound,MatchStatus,TeamFinance,InstitutionFinance)

def league_seasons(s,year):
    return {x.competition.division:x for x in s.query(Season).join(Competition).filter(
        Competition.country.has(code="JHT"),Competition.gender=="F",
        Competition.type==CompetitionType.LEAGUE,Season.name==str(year))}

def division_sizes(s):
    out=defaultdict(list)
    for name,d in s.query(Season.name,Competition.division).join(Competition).filter(
            Competition.country.has(code="JHT"),Competition.gender=="F",Competition.type==CompetitionType.LEAGUE):
        out[name].append(d)
    return {k:sorted(v) for k,v in out.items()}

def admission_count(size,elapsed):
    """Two entrants after at least two years; open a new tier with eight."""
    if size<12:return min(2,12-size) if elapsed>=2 else 0
    return 8 if elapsed>=4 else 0

def new_teams(s,country,year,division,count):
    from seed_femenino import make_team_f,make_players_f
    from club_management import tier
    rng=random.Random(f"johto-women:{year}:{division}")
    base=tier("JHT","F",division)
    male=s.query(Team).filter_by(country_id=country.id,gender="M",is_active=True,parent_team_id=None).order_by(Team.id).all()
    funds={f.team_id:f.balance for f in s.query(TeamFinance).join(Team).filter(Team.country_id==country.id)}
    states={f.club_id:f.status for f in s.query(InstitutionFinance).join(Club).filter(Club.country_id==country.id)}
    used_clubs={cid for cid, in s.query(Team.club_id).filter_by(country_id=country.id,gender="F") if cid is not None}
    names={n for n, in s.query(Team.name).filter_by(country_id=country.id,gender="F")}
    eligible=[t for t in male if t.club_id and t.club.is_active and t.club_id not in used_clubs
              and states.get(t.club_id,"solvent")=="solvent" and funds.get(t.id,0)>=base
              and t.name+" Femenino" not in names]
    rng.shuffle(eligible)
    # Strong institutions and traditional academies more likely to establish sections,
    # without making the outcome deterministic by sporting reputation alone.
    eligible.sort(key=lambda t:-(rng.random()+.5*(t.city=="Malva")+.004*(t.attack or 50)))
    places=[t.city for t in male if t.city] or ["Malva","Trigal","Iris","Olivino"]
    independent=("Bellossom","Lanturn","Espeon","Ampharos","Azumarill","Sunflora","Jumpluff",
                 "Ledian","Furret","Noctowl","Togetic","Misdreavus","Ariados","Corsola","Quagsire")
    created=[]
    # Each wave includes both types if eligible institutions exist.
    for i in range(count):
        if eligible and i%2==0:
            root=eligible.pop(0)
            eligible=[t for t in eligible if t.club_id!=root.club_id]
            club=root.club;name=root.name+" Femenino";city=root.city
            note="Sección femenina; capital de constitución externo, presupuesto propio"
        else:
            for _ in range(300):
                city=rng.choice(places);name=f"CFF {rng.choice(independent)} de {city}"
                if name not in names:break
            else:name=f"CFF {city} {year}-{i+1}"
            note="Club femenino independiente; capital fundacional externo"
            club=Club(country_id=country.id,name=name,city=city,founded=year,is_active=True,status_note=note)
            s.add(club)
        names.add(name)
        t=make_team_f(name,"S",country)
        t.club=club;t.city=city;t.founded=year;t.size="S";t.parent_team_id=None
        # Enter at development level even if the parent is an elite men's club.
        power=max(30,65-8*(division-1));t.attack=round(power+rng.uniform(-5,5),1)
        t.defense=round(power-2+rng.uniform(-5,5),1)
        s.add(t);s.flush()
        players=make_players_f(t)
        for p in players:
            p.birth_date=datetime(year-rng.randint(18,29),1,1)
            for attr in ("overall","pace","shooting","passing","defending"):
                setattr(p,attr,round(max(25,min(88,getattr(p,attr)+power-74)),1))
        s.add_all(players)
        # Capital subscribed for the new institution/section, never withdrawn
        # retroactively from the men's closed accounts.
        s.add(TeamFinance(team_id=t.id,balance=base))
        created.append(t)
    s.flush()
    return created

ROUND_BY_SIZE={128:MatchRound.ROUND_OF_128,64:MatchRound.ROUND_OF_64,32:MatchRound.ROUND_OF_32,
               16:MatchRound.ROUND_OF_16,8:MatchRound.QUARTERFINAL,4:MatchRound.SEMIFINAL,2:MatchRound.FINAL}

def cup_schedule(s,cup,teams,stage_size,round_index=0):
    """Stage size is the next power of two; byes are registered in the cup."""
    rng=random.Random(f"johto-w-cup:{cup.name}:{stage_size}")
    teams=sorted(teams,key=lambda t:t.id);rng.shuffle(teams)
    # n entrants reduce to stage_size/2, with remaining entrants on bye.
    games=len(teams)-stage_size//2
    if not 0<games<=len(teams)//2:raise ValueError("Cuadro femenino inválido")
    for i in range(games):
        s.add(Match(season=cup,home_team=teams[2*i],away_team=teams[2*i+1],
                    round=ROUND_BY_SIZE[stage_size],status=MatchStatus.SCHEDULED,
                    scheduled_at=datetime(int(cup.name),3,1)+timedelta(days=28*round_index),notes="copa_johto_f"))
    s.flush()

def simulate_cup(s,runner,cup,penalties):
    from kanto import winner
    if cup.is_finished:return
    entrants=[ts.team for ts in cup.team_seasons]
    size=1<<(len(entrants)-1).bit_length()
    active=entrants
    for stage in range(size.bit_length()-1,0,-1):
        n=2**stage
        matches=s.query(Match).filter_by(season_id=cup.id,round=ROUND_BY_SIZE[n]).order_by(Match.id).all()
        if not matches:
            cup_schedule(s,cup,active,n,size.bit_length()-1-stage)
            matches=s.query(Match).filter_by(season_id=cup.id,round=ROUND_BY_SIZE[n]).order_by(Match.id).all()
        ids=[tid for m in matches for tid in (m.home_team_id,m.away_team_id)]
        if len(set(ids))!=len(ids) or not set(ids)<={t.id for t in active} or len(matches)!=len(active)-n//2:
            raise ValueError("Participantes inconsistentes en Copa femenina")
        winners=[t for t in active if t.id not in ids]
        for m in matches:
            if m.status==MatchStatus.SCHEDULED:
                runner.simulate_match(m,verbose=False)
                if m.home_score==m.away_score:
                    _,notes=penalties(m);m.notes=(m.notes or "")+notes
            w=winner(m)
            if m.status!=MatchStatus.FINISHED or w is None:raise ValueError("Copa femenina sin ganador")
            winners.append(w)
        active=winners;s.commit()
    cup.is_finished=True;s.commit()

def advance(s,year):
    """Generate the next course exactly once: existing seasons are immutable."""
    from johto_reform import tables
    from season_manager import _round_robin
    from club_management import process_offseason
    prior=league_seasons(s,year-1)
    if not prior:raise ValueError("No hay temporada femenina anterior")
    if league_seasons(s,year):raise ValueError("La temporada femenina ya existe")
    if any(not x.is_finished for x in prior.values()):raise ValueError("Termina todas las divisiones femeninas antes de avanzar")
    country=next(iter(prior.values())).competition.country
    cup_comp=s.query(Competition).filter_by(country_id=country.id,gender="F",type=CompetitionType.CUP).one()
    last_cup=s.query(Season).filter_by(competition_id=cup_comp.id,name=str(year-1)).one()
    if not last_cup.is_finished:raise ValueError("Termina la Copa femenina antes de avanzar")
    members={d:[ts.team for ts in season.team_seasons] for d,season in sorted(prior.items())}
    ranks={d:[st.team for st in tables(s,season)[1]] for d,season in prior.items()}
    if any(len(ranks[d])!=len(members[d]) for d in members):raise ValueError("Clasificación femenina incompleta")
    for d in range(1,max(members)):
        up=ranks[d+1][:2];down=ranks[d][-2:]
        for t in down:
            members[d].remove(t);members[d+1].append(t)
        for t in up:
            members[d+1].remove(t);members[d].append(t)
        for ts in prior[d].team_seasons:
            if ts.team in down:ts.is_relegated=True
        for ts in prior[d+1].team_seasons:
            if ts.team in up:ts.is_promoted=True
    bottom=max(members);count=len(members[bottom])
    first=int(s.query(Season.name).filter_by(competition_id=prior[bottom].competition_id).order_by(Season.name).first()[0])
    # Founding year is known for new sections; legacy clubs may have older histories.
    last=max([first]+[t.founded for ts in members.values() for t in ts if t.founded and first<=t.founded<year
                      and not (t.club and t.club.predecessor_club_id)])
    n=admission_count(count,year-last)
    if count==12 and n and bottom<6:
        bottom+=1;members[bottom]=[]
    elif count==12:n=0
    if n:members[bottom].extend(new_teams(s,country,year,bottom,n))
    result={}
    for d,teams in sorted(members.items()):
        comp=prior[d].competition if d in prior else Competition(country=country,name=f"Liga Johto Femenina División {d}",
                short_name=f"LJF{d}",type=CompetitionType.LEAGUE,gender="F",division=d,is_active=True)
        season=Season(competition=comp,name=str(year),start_date=datetime(year,1,18),end_date=datetime(year,12,14))
        s.add(season);s.flush()
        for t in teams:
            s.add(TeamSeason(season=season,team=t,group_number=1))
            s.add(Standing(season=season,team=t))
        # A balanced 3-leg base for the split: the same construction as Johto M.
        games=_round_robin(teams,season,datetime(year,1,18),f"div{d}_grupo1",3 if len(teams)==12 else 4)
        if len(teams)==12:
            last_leg=[m for m in games if m.matchday>22]
            # Orient the third leg by cyclic tournament (5 or 6 home games).
            ix={t.id:i for i,t in enumerate(teams)}
            for m in last_leg:
                a,b=ix[m.home_team.id],ix[m.away_team.id]
                diff=(b-a)%12
                if diff>6 or (diff==6 and a>=6):m.home_team,m.away_team=m.away_team,m.home_team
        s.add_all(games);result[d]=season.id
    cup=Season(competition=cup_comp,name=str(year),start_date=datetime(year,3,1),end_date=datetime(year,9,30))
    s.add(cup);s.flush()
    all_teams=[]
    for d,teams in sorted(members.items()):
        for t in teams:
            s.add(TeamSeason(season=cup,team=t,group_number=d));all_teams.append(t)
    cup_schedule(s,cup,all_teams,1<<(len(all_teams)-1).bit_length())
    s.flush();process_offseason(s,"JHT","F",year-1)
    return {"season_liga_id":result[1],"season_copa_id":cup.id,"divisions":result,"new_teams":n}
