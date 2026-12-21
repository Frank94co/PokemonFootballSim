"""Alola: ligas insulares, clasificación anual y finales neutrales en Manalo."""
from kanto import *
from season_manager import _round_robin
from collections import Counter

ISLANDS=("Melemele","Akala","Ula-Ula")
SLUGS=("melemele","akala","ula-ula")
SIZES=(8,8,6)
LEAGUES=tuple("league:"+x for x in SLUGS)
CUPS=tuple("cup:"+x for x in SLUGS)
VENUE="Estadio Manalo"
LOCAL_VENUES=("Hau'oli","Kantai","Malíe")
KEYS=("championship","cup","women:league","women:cup","supercup","women:supercup",*LEAGUES,*CUPS)

def alola_competitions(session):
    return {c.short_name:c for c in session.query(Competition).filter(Competition.country.has(code="ALO"))}
def alola_seasons(session,year):
    return {k:s for k,c in alola_competitions(session).items() if (s:=session.query(Season).filter_by(competition_id=c.id,name=str(year)).first())}
def catalogue():
    return json.loads(Path(__file__).with_name("catalogo_alola.json").read_text(encoding="utf8"))["teams"]

def seed_alola(session,year=2025):
    if session.query(Country).filter_by(code="ALO").first():raise ValueError("Alola ya está inicializada")
    country=Country(code="ALO",name="Alola");session.add(country);session.flush()
    cs={}
    def comp(key,name,kind,gender="M"):
        c=Competition(country=country,name=name,short_name=key,type=kind,division=1 if kind==CompetitionType.LEAGUE else None,gender=gender)
        session.add(c);cs[key]=c
    for island,lk,ck in zip(ISLANDS,LEAGUES,CUPS):
        comp(lk,f"Campeonato de {island}",CompetitionType.LEAGUE)
        comp(ck,f"Copa de {island}",CompetitionType.CUP)
    comp("championship","Campeonato de Alola",CompetitionType.CUP)
    comp("cup","Copa de Alola",CompetitionType.CUP)
    comp("women:league","Liga femenina de Alola",CompetitionType.LEAGUE,"F")
    comp("women:cup","Copa femenina de Alola",CompetitionType.CUP,"F")
    comp("supercup","Supercopa de Alola",CompetitionType.SUPERCOPA)
    comp("women:supercup","Supercopa femenina de Alola",CompetitionType.SUPERCOPA,"F")
    teams=[];clubs={}
    for r in catalogue():
        cid=r["institution_id"]
        if cid not in clubs:
            club=Club(country_id=country.id,catalog_key=cid,name=r["institution_name"],city=r["city"],status_note=r["history"])
            clubs[cid]=club;session.add(club)
        t=make_team(r["name"],1,country,"M" if r["size"]=="M" else "S")
        t.club=clubs[cid];t.catalog_key=r["team_id"];t.city=r["city"];t.territory=r["association"];t.gender=r["gender"];t.size=r["size"];t.stadium=r["stadium"]
        t.attack=r["initial_attack"];t.defense=r["initial_defense"]
        session.add(t);teams.append(t)
        players=make_players(t,1) if t.gender=="M" else make_players_f(t)
        for p in players:
            for attr in ("overall","pace","shooting","passing","defending"):
                setattr(p,attr,max(1,min(99,getattr(p,attr)+(t.attack-80)*.65)))
        session.add_all(players)
    session.flush()
    prepare_year(session,year,cs,teams)
    session.commit();return {"teams":len(teams),"clubs":len(clubs),"competitions":len(cs)}

def enroll(session,s,teams):
    session.add_all([TeamSeason(season=s,team=t,group_number=1) for t in teams]);session.flush()

def prepare_year(session,year,cs,teams,previous=None):
    ss={k:new_season(session,c,year) for k,c in cs.items() if previous is not None or "supercup" not in k}
    def league(k,clubs):
        enroll(session,ss[k],clubs)
        # First Saturday of March, then weekly.
        start=datetime(year,3,1,16);start+=timedelta(days=(5-start.weekday())%7)
        session.add_all(_round_robin(clubs,ss[k],start,k,2))
        session.add_all([Standing(season=ss[k],team=t) for t in clubs])
    for island,lk,ck,size in zip(ISLANDS,LEAGUES,CUPS,SIZES):
        clubs=[t for t in teams if t.gender=="M" and t.territory==island]
        if len(clubs)!=size:raise ValueError("Cupo insular incorrecto")
        league(lk,clubs);enroll(session,ss[ck],clubs)
    women=[t for t in teams if t.gender=="F"]
    if len(women)!=6:raise ValueError("Cupo femenino incorrecto")
    league("women:league",women);enroll(session,ss["women:cup"],women)
    if previous:
        a,b=finalists(session,previous["championship"])
        c,_=finalists(session,previous["cup"])
        enroll(session,ss["supercup"],[a,c if c.id!=a.id else b])
        t=standings_groups(session,previous["women:league"])[1];a,b=t[0].team,t[1].team
        c,_=finalists(session,previous["women:cup"])
        enroll(session,ss["women:supercup"],[a,c if c.id!=a.id else b])
    session.flush();return ss

def finalists(session,s):
    m=session.query(Match).filter_by(season_id=s.id,round=MatchRound.FINAL).one()
    w=winner(m)
    if w is None:raise ValueError("Final sin ganador")
    return w,m.away_team if m.home_team_id==w.id else m.home_team

def qualifier_list(session,ss,previous,kind,year):
    """Three island champions + defending champion, or local runner-up if duplicate."""
    if kind=="championship":
        pairs=[tuple(st.team for st in standings_groups(session,ss[k])[1][:2]) for k in LEAGUES]
    else:pairs=[finalists(session,ss[k]) for k in CUPS]
    teams=[p[0] for p in pairs]
    if previous:
        defending,_=finalists(session,previous[kind])
        if defending.id in {t.id for t in teams}:
            extra=pairs[next(i for i,t in enumerate(teams) if t.id==defending.id)][1]
        else:extra=defending
    else:
        # Manalo itself has no football association: rotate the extra inaugural berth.
        extra=pairs[year%3][1]
    result=teams+[extra]
    if len({t.id for t in result})!=4:raise ValueError("Clasificados duplicados")
    return result

def play_bracket(session,s,teams,year,runner,dates,venue,neutral_all=False):
    """Single-leg bracket, random byes and neutral finals. Dates ordered by round."""
    if s.is_finished:return
    if session.query(Match).filter_by(season_id=s.id).count():raise ValueError("Cuadro incompleto")
    active=list(teams);divisions={t.id:1 for t in active};round_i=0
    while len(active)>1:
        random.shuffle(active);n=len(active);power=2**int(math.log2(n))
        target=n//2 if n==power else power
        n_games=n-target;next_teams=active[2*n_games:]
        # A six-team cup has two quarterfinals with two byes.
        bracket=target*2
        label={8:"Cuartos de final",4:"Semifinales",2:"Final"}.get(bracket,"Preliminar")
        for i in range(0,2*n_games,2):
            neutral=neutral_all or bracket==2
            stage=f"{label}|Sede: {venue if neutral else active[i].stadium}"
            next_teams.append(knockout(session,runner,s,active[i],active[i+1],stage,bracket,dates[round_i],divisions,neutral))
        active=next_teams;round_i+=1
    s.is_finished=True;session.flush()

def simulate_alola(session,year):
    ss=alola_seasons(session,year)
    if "championship" not in ss:raise ValueError("Temporada inexistente")
    previous=alola_seasons(session,year-1);runner=LeagueRunner(session)
    # Supercups only when the previous season exists.
    for i,k in enumerate(("supercup","women:supercup")):
        if k in ss and not ss[k].is_finished:
            play_bracket(session,ss[k],[m.team for m in league_members(session,ss[k])],year,runner,[datetime(year,2,10+i,18)],VENUE,True)
    session.commit()
    for k in (*LEAGUES,"women:league"):
        if not ss[k].is_finished:runner.simulate_season(ss[k].id,verbose=False)
    def wed(month,day):
        date=datetime(year,month,day,18)
        return date+timedelta(days=(2-date.weekday())%7)
    dates=[wed(3,15),wed(4,15),wed(6,1)]
    for k,venue in zip(CUPS,LOCAL_VENUES):
        if not ss[k].is_finished:
            play_bracket(session,ss[k],[m.team for m in league_members(session,ss[k])],year,runner,dates,venue)
    if not ss["women:cup"].is_finished:
        play_bracket(session,ss["women:cup"],[m.team for m in league_members(session,ss["women:cup"])],year,runner,[wed(4,1),wed(7,1),datetime(year,8,8,16)],VENUE)
    for k,days in [("championship",[datetime(year,7,12,18),datetime(year,8,15,18)]),("cup",[datetime(year,7,19,18),datetime(year,8,22,18)])]:
        if not ss[k].is_finished:
            participants=qualifier_list(session,ss,previous,k,year)
            enroll(session,ss[k],participants)
            play_bracket(session,ss[k],participants,year,runner,days,VENUE,True)
    session.commit()

def close_alola(session,year):
    ss=alola_seasons(session,year)
    if not ss or any(not s.is_finished for s in ss.values()):raise ValueError("Completa toda la temporada antes de cerrar")
    if alola_seasons(session,year+1):raise ValueError("La temporada siguiente ya existe")
    teams=session.query(Team).filter(Team.country.has(code="ALO"),Team.is_active.is_(True)).order_by(Team.id).all()
    prepare_year(session,year+1,alola_competitions(session),teams,ss)
    from club_management import process_offseason
    for gender in ("M","F"):process_offseason(session,"ALO",gender,year)
    session.commit()
    return {"year":year+1,"teams":len(teams),"movements":[]}
