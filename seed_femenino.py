"""
seed_femenino.py — Seed para la Liga Johto Femenina

Estructura inicial:
  Primera Femenina: 8 equipos, 1 grupo, 4 vueltas (28 jornadas)
  Copa Johto Femenina: 8 equipos (ronda de 8 → cuartos → semis → final)

Tamaños:
  Grandes (G): Deportivo Caña Áurea, Llamas de Endrino
  Medianos (M): Atlético Olivo, CDF Orquídea, Ecruteak AU
  Pequeños (S): CFF Kunoichi Cedro, Escorcia CFF, Alas de Malva
"""

import random
from player_names import generate_name, REGION_NAMES
from datetime import datetime, timedelta
from models import (
    get_engine, init_db, get_session,
    Country, Competition, Season, Team, TeamSeason,
    Player, Match, Standing,
    CompetitionType, MatchStatus, MatchRound,
)

random.seed(2025)

# ─────────────────────────────────────────
# EQUIPOS
# ─────────────────────────────────────────

TEAMS_F = [
    # Grandes
    ("Deportivo Caña Áurea",  "G"),
    ("Llamas de Endrino",     "G"),
    # Medianos
    ("Atlético Olivo",        "M"),
    ("CDF Orquídea",          "M"),
    ("Ecruteak AU",           "M"),
    # Pequeños
    ("CFF Kunoichi Cedro",    "S"),
    ("Escorcia CFF",          "S"),
    ("Alas de Malva",         "S"),
]

# Rating base de la única división femenina
# Intencionalmente algo por debajo de Div1 masculina (mismo país, diferente circuito)
BASE_ATTACK  = 74.0
BASE_DEFENSE = 71.0
SIZE_OFFSET  = {"G": +8.0, "M": 0.0, "S": -8.0}

SQUAD_POSITIONS_F = [
    ("GK",  1), ("DEF", 2), ("DEF", 3), ("DEF", 4), ("DEF", 5),
    ("MID", 6), ("MID", 7), ("MID", 8), ("MID", 9),
    ("FWD",10), ("FWD",11),
    ("GK", 12),
    ("DEF",13), ("DEF",14), ("DEF",15),
    ("MID",16), ("MID",17), ("MID",18), ("MID",19),
    ("FWD",20), ("FWD",21), ("FWD",22),
    ("MID",23), ("FWD",24), ("MID",25),
]

# ─────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────

def noise(base: float, sd: float = 6.0) -> float:
    return round(max(25.0, min(97.0, base + random.gauss(0, sd))), 1)

def make_team_f(name: str, size: str, country: Country) -> Team:
    off = SIZE_OFFSET[size]
    team_var = random.gauss(0, 3)
    return Team(
        country=country,
        name=name,
        short_name=None,
        attack=noise(BASE_ATTACK + off + team_var),
        defense=noise(BASE_DEFENSE + off + team_var),
        morale=50.0,
        gender="F",
        is_active=True,
    )

def make_players_f(team: Team) -> list[Player]:
    region = team.country.code
    used = set()
    players = []
    for pos, dorsal in SQUAD_POSITIONS_F:
        is_titular = dorsal <= 11
        sub_penalty = 0 if is_titular else random.uniform(3, 10)
        base = BASE_ATTACK if pos == "FWD" else (
            BASE_ATTACK - 8 if pos in ("GK", "DEF") else BASE_ATTACK - 4
        )
        base -= sub_penalty
        first, last = generate_name(region, "F", used=used)
        used.add((first, last))
        players.append(Player(
            team=team,
            first_name=first,
            last_name=last,
            position=pos,
            dorsal=dorsal,
            is_titular=is_titular,
            nationality=REGION_NAMES[region],
            overall=noise(base),
            pace=noise(base),
            shooting=noise(base),
            passing=noise(base),
            defending=noise(base),
            stamina=noise(50 + (10 if not is_titular else 0)),
        ))
    return players

def round_robin_4legs(teams: list, season: Season, start_date: datetime) -> list[Match]:
    """4 vueltas: ida · vuelta · 2ª ida · 2ª vuelta"""
    matches = []
    n = len(teams)
    schedule = list(range(n))
    jpv = n - 1  # jornadas por vuelta

    for leg in range(4):
        fixed    = schedule[0]
        rotating = schedule[1:]
        es_vuelta = (leg % 2 == 1)
        for md in range(jpv):
            matchday = md + 1 + jpv * leg
            date     = start_date + timedelta(weeks=matchday - 1)
            pairs = [(fixed, rotating[-1])] + [
                (rotating[i], rotating[-(i + 2)])
                for i in range(len(rotating) // 2)
            ]
            for hi, ai in pairs:
                home = teams[ai] if es_vuelta else teams[hi]
                away = teams[hi] if es_vuelta else teams[ai]
                matches.append(Match(
                    season=season,
                    home_team=home,
                    away_team=away,
                    matchday=matchday,
                    round=MatchRound.REGULAR,
                    status=MatchStatus.SCHEDULED,
                    scheduled_at=date,
                    notes="div1f_grupo1",
                ))
            rotating = [rotating[-1]] + rotating[:-1]
    return matches

# ─────────────────────────────────────────
# SEED PRINCIPAL
# ─────────────────────────────────────────

def seed_femenino(year: int = 2025, engine=None):
    engine  = engine or get_engine()
    init_db(engine)
    session = get_session(engine)

    print("🌸 Iniciando seed Liga Johto Femenina...")

    # País (ya debe existir, creado por seed_johto)
    country = session.query(Country).filter_by(code="JHT").first()
    if not country:
        raise RuntimeError("Ejecuta seed_johto primero — el país JHT no existe.")

    from johto_women import league_seasons,advance
    existing=league_seasons(session,year)
    if existing:
        cup=session.query(Season).join(Competition).filter(
            Competition.country_id==country.id,Competition.gender=="F",Competition.type==CompetitionType.CUP,
            Season.name==str(year)).first()
        result={"season_liga_id":existing[1].id,"season_copa_id":cup.id if cup else None,"divisions":{d:x.id for d,x in existing.items()}}
        session.close();return result
    if session.query(Season).join(Competition).filter(Competition.country_id==country.id,
            Competition.gender=="F",Competition.type==CompetitionType.LEAGUE).first():
        try:
            result=advance(session,year);session.commit();return result
        finally:session.close()

    # ── Competición y temporada ────────────
    comp_f = session.query(Competition).filter_by(
        country_id=country.id,
        name="Liga Johto Femenina Primera",
    ).first()
    if not comp_f:
        comp_f = Competition(
            country=country,
            name="Liga Johto Femenina Primera",
            short_name="LJF",
            type=CompetitionType.LEAGUE,
            division=1,
            gender="F",
            is_active=True,
        )
        session.add(comp_f)

    copa_f = session.query(Competition).filter_by(
        country_id=country.id,
        name="Copa Johto Femenina",
    ).first()
    if not copa_f:
        copa_f = Competition(
            country=country,
            name="Copa Johto Femenina",
            short_name="CJF",
            type=CompetitionType.CUP,
            division=None,
            gender="F",
            is_active=True,
        )
        session.add(copa_f)

    session.flush()

    # ── Season ────────────────────────────
    season_f = session.query(Season).filter_by(
        competition_id=comp_f.id, name=str(year)
    ).first()
    if not season_f:
        season_f = Season(
            competition=comp_f,
            name=str(year),
            start_date=datetime(year, 1, 18),
            end_date=datetime(year, 12, 14),
        )
        session.add(season_f)
        session.flush()

    season_copa_f = session.query(Season).filter_by(
        competition_id=copa_f.id, name=str(year)
    ).first()
    if not season_copa_f:
        season_copa_f = Season(
            competition=copa_f,
            name=str(year),
            start_date=datetime(year, 3, 1),
            end_date=datetime(year, 8, 31),
        )
        session.add(season_copa_f)
        session.flush()

    # ── Equipos ───────────────────────────
    teams_obj = []
    for name, size in TEAMS_F:
        t = session.query(Team).filter_by(name=name, gender="F", country_id=country.id).first()
        if not t:
            t = make_team_f(name, size, country)
            session.add(t)
            session.flush()
            for p in make_players_f(t):
                session.add(p)
        teams_obj.append(t)
        # Inscribir en temporada
        if not session.query(TeamSeason).filter_by(
            team_id=t.id, season_id=season_f.id
        ).first():
            session.add(TeamSeason(team=t, season=season_f))

    print(f"  ✔ {len(teams_obj)} equipos femeninos")

    # ── Fixture de liga (4 vueltas) ───────
    existing = session.query(Match).filter_by(season_id=season_f.id).count()
    if existing == 0:
        start = datetime(year, 1, 18)
        matches = round_robin_4legs(teams_obj, season_f, start)
        for m in matches:
            session.add(m)
        print(f"  ✔ {len(matches)} partidos de liga ({len(matches) // (len(teams_obj)//2)} jornadas)")
    else:
        print(f"  ⚠ Fixture ya existe ({existing} partidos)")

    # ── Copa Femenina (ronda de 8) ────────
    existing_copa = session.query(Match).filter_by(season_id=season_copa_f.id).count()
    if existing_copa == 0:
        shuffled = teams_obj[:]
        random.shuffle(shuffled)
        copa_date = datetime(year, 4, 5)
        for i in range(0, len(shuffled), 2):
            ha, ab = shuffled[i], shuffled[i + 1]
            for t in (ha, ab):
                if not session.query(TeamSeason).filter_by(
                    team_id=t.id, season_id=season_copa_f.id
                ).first():
                    session.add(TeamSeason(team=t, season=season_copa_f))
            session.add(Match(
                season=season_copa_f,
                home_team=ha,
                away_team=ab,
                round=MatchRound.QUARTERFINAL,
                status=MatchStatus.SCHEDULED,
                scheduled_at=copa_date,
                notes="copa_johto_f",
            ))
        print(f"  ✔ Copa Femenina: {len(shuffled)//2} partidos (cuartos)")

    previous=session.query(Season).filter_by(competition_id=comp_f.id,name=str(year-1)).first()
    if previous and previous.is_finished:
        from club_management import process_offseason
        process_offseason(session,"JHT","F",year-1)
    session.commit()
    print("🌸 Seed femenino completado.")
    result = {"season_liga_id": season_f.id, "season_copa_id": season_copa_f.id}
    session.close()
    return result


if __name__ == "__main__":
    seed_femenino(year=2025)
