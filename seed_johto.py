"""
seed_johto.py — Seed completo para la Liga Johto (292 equipos, 6 divisiones)

Estructura:
  Primera  : 10 equipos, 1 grupo
  Segunda  : 10 equipos, 1 grupo
  Tercera  : 20 equipos, 2 grupos de 10
  Cuarta   : 30 equipos, 3 grupos de 10
  Quinta   : 60 equipos, 3 grupos de 20
  Sexta    : 162 equipos, 9 grupos de 18
  Copa Johto: todos las divisiones

Ejecutar: python seed_johto.py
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
# EQUIPOS POR DIVISIÓN
# ─────────────────────────────────────────

DIV1 = [
    "CA Trigal", "Deportivo Olívico", "ADV Kabuki", "Sporting Dragonite",
    "Cerezo FC", "Gyarados FC", "Atl. Sudowoodo", "UD Volcánica",
    "SCD Pluma Blanca", "CD Céfiro",
]

DIV2 = [
    "UD Glaciar", "Zidra Shuckle", "CA Islas Remolino", "CD Relojeros",
    "AC Azumarill", "CA Vivero", "CF Trueno", "CS Magnético",
    "Deportes Viento Norteño", "Imperial de Endrino",
]

DIV3 = [
    # Grupo A
    "AD Bellsprout", "Sakura Atlético", "Arcoíris AD", "CP Planicie",
    "Parque Nacional SC", "Cristalera de Iris", "CA Yerbabuena",
    "Insectario Antón", "SD Mortero", "SD Scyther",
    # Grupo B
    "BP Quercus", "CD Orquídea", "CD Pyrus", "GD Farense",
    "CP Durazno", "Monte Plateado FC", "CA Montañero de Endrino",
    "Radio Trigal", "SD Caoba Shinobi", "Jynx Deportivo",
]

DIV4 = [
    # Grupo A
    "Independiente Primavera", "Estudiantes de Cerezo", "Alfabeto RACF",
    "CD Mirto", "Pegaso de Malva", "Marítimo Sakura", "JD Poliwrath",
    "Melocotón CA", "Atlético Ursaring", "CR Exploradores",
    # Grupo B
    "AD Club Safari", "SD Tauros", "CD Houndoom", "AV Roca Roja",
    "Banana Atlético", "CD Azalea", "SCD Aníbal Barca", "SD Escarlata",
    "Burbujas SDyC", "AD Terramusiana",
    # Grupo C
    "SD Ciruelo", "AC Rikishii", "Mineral CF", "Sports Volcánico",
    "Atlético Ampharos", "CF Piloswine", "Liga Deportiva de Iris",
    "ED Cedro", "SCA Tyrogue", "Atlético Hitmontop",
]

DIV5 = [
    # Grupo A (20)
    "New Bark SC", "CA Gligar", "SD Malus", "Valfloridia SCD",
    "CD Catalia", "JD Crobat", "CA Diente de León", "Atlético Tohjo",
    "AC Orégano", "SD Togetic", "AC Plateado", "UD Politoed",
    "Milenaria CF", "Atlético de la Y", "CD Noctowl", "AS Olmo",
    "AD Girasol", "SD Corona Dorada", "SD Wobbuffet", "Pescadores 31 SA",
    # Grupo B (20)
    "San Antonio Deportivo", "Arroceros CF", "CD Rosamarinus",
    "Atlético Scizor", "Fauces CF", "CD Musa", "CA Tempestad",
    "TDC Punto Azul", "Cultural de la 35", "IA Azulejo",
    "Atlético Grano de Oro", "Aranja Shuckle", "Colmena CF",
    "Oro Blanco CF", "AS Arqueólogo", "CRD Bonguri Arcoíris",
    "Atlético Amortiguador", "Rododendro Atlético", "Caña Áurea Atlético",
    "Marítimo Cuadragésimo",
    # Grupo C (20)
    "SC Mistrío", "Magikarp FC", "Club Olívico", "Atlético Castañeda",
    "Niebla SCD", "Atlético Dratini", "Rising FC", "Serpefierro CF",
    "CA Lacustre", "Unión Marion", "Edelweiss CF", "Swinub CD",
    "Místicas Iris SCD", "Atlético Porteño", "AD Rolifante",
    "CD Bergamotero", "CD Espinanegra", "SD Verbenal",
    "Petralba 39 CF", "Deportivo Ébano",
]

DIV6 = [
    # Grupo 1 (18)
    "Vía 29 FC", "Coraza Aérea CF", "AC Luparina", "SD Ladereña",
    "CD Piromusa", "Hércules de la Ladera", "CD Fortaleza", "CD Ribereño",
    "Montañeros de la Unión", "SD Escorpiagudo", "CD Plateado",
    "Tyranitar SD", "Megatón Sportivo", "CAFB Rivera", "Azucena CF",
    "CRD Argénteo", "Camino de la Montaña CF", "Atlético Leodente",
    # Grupo 2 (18)
    "EDF Ariados", "Atlético Florando", "Deportivo Ficus",
    "CPD Cerezo Norte", "CS Manzanero", "CA Agua Mística",
    "SD Vigesimoséptima", "Vía 30 FC", "CD Duraznero", "Atlético Úlmico",
    "Sportivo Dunsparce", "CD Rosal", "Atlético Ortigal", "SD Menta",
    "Base Sakura Atlético", "Atl. Puerto Primavera", "Athl. Oram",
    "SA Catalia",
    # Grupo 3 (18)
    "AD Violeta", "Gimnasio de las Alas", "CRD Clorofila",
    "Deportivo Zafiro", "Atl. Butterfree", "As de la Hoja",
    "CyD Stantler", "SD Bolaclavos", "Matamoscas CF", "Atl. Caquic",
    "Indep. Victreebel", "Roost Athletic", "CD Aranja", "Bonsly CD",
    "Tripleta de Malva", "CD Pidgeot", "SPD Monacal", "Estudiantes de Malva",
    # Grupo 4 (18)
    "CD Globo Veneno", "CD Semilla Milagro", "Lapras Venusino FC",
    "ADR Metálico", "CD Quagsire", "AD Delorean", "CD Rafael Alvear",
    "AD Bonguriana", "Deportivo Xatu", "Atlético Antonense",
    "CA Psicotiempo", "Atlético Carbonífero", "SCD Puerro Duro",
    "Atlético Slowbro", "Base CD Azalea", "SD Slowking",
    "Atlético del Santuario", "Pescadores 32 SA",
    # Grupo 5 (18)
    "AD Roca Amarilla", "CD Solidago", "Marítimo de Trigal",
    "APD Centenal", "SD Subterránea", "Atlético del Parque",
    "Deportivo Florista", "AC Ledian", "ACD Comercial",
    "Vecinal de la Guardia", "Deportivo del Comercio", "AU Rodamiento",
    "GDA Ferrovial de Johto", "Atlético Convencional", "Atlético Clefable",
    "CD Blanquense", "Deportivo Clariano", "JD Comunicaciones",
    # Grupo 6 (18)
    "SD Linterna Marina", "SD Rape Linterna", "SD Farmaceuta",
    "Atlético Romero", "SD Baobab", "Deportivo Corsola", "SD Anemonae",
    "CD Palmpona", "CD Centaurea", "CA Remolino Base",
    "Club de Buceo Roca Roja", "Deportivo Occidental",
    "Atlético Flor de Lis", "Atlético Acantilado", "Nunchuck de Orquídea",
    "CA Ultimia Safari", "CA Peñasco 47", "Puerta Safari CF",
    # Grupo 7 (18)
    "Atlético Torre Quemada", "Campanario Iris CF", "SD Misdreavus",
    "Cactus SCD", "Gimnástica del Monte", "CA Centinodial",
    "Atlético Marill", "Deportivo Amaranto", "Deportivo Sófora",
    "Montaña Norte CF", "AC Seiscuadrado", "Guardia Kabuki SCD",
    "CDA Teca", "CD Espino", "CD Mortero", "Pluma Dorada SC",
    "CD Cidrón", "Atlético de las Artes",
    # Grupo 8 (18)
    "CDA Débora Draco", "Petralba 39 CF", "Astillero Olivo CF",
    "Aipom Deportivo", "Atlético Rudiense", "Club Naval de Olivo",
    "EDF Olívicas", "Atlético SS Aqua", "JD Asahi", "CD Forysthia",
    "CD Granja 39", "Jazmín Olívico", "Steamboat FC",
    "Deportivo Clementino", "Vía 38 FC", "CD Mikan", "Hésperis CF",
    "SA Limonera",
    # Grupo 9 (18)
    "AD Kingdra", "Fortaleza SCD", "SD Albaricoque", "SCD Pirolisco",
    "AD Lance Draconiano", "CD Smoochum", "CD Escama Dragón",
    "Deportivo Guarida", "AD Junípero", "SCD Alfredo Yanagi",
    "Deportivo Pícea", "Escuela Horsea", "SC Los Almendros",
    "Atlético Carámbano", "Vipera Endrino", "EA Nordeste",
    "Dragón de Endrino", "SA Dracopulso",
]

# ─────────────────────────────────────────
# RATINGS BASE POR DIVISIÓN (con ruido)
# ─────────────────────────────────────────

DIVISION_RATINGS = {
    1: (80, 77),   # (attack_base, defense_base)
    2: (72, 70),
    3: (64, 62),
    4: (56, 54),
    5: (48, 46),
    6: (40, 38),
    7: (36, 34), 8: (31, 29), 9: (26, 24), 10: (21, 19),
}

# Offset de rating según tamaño del equipo
SIZE_OFFSET = {"G": +8.0, "M": 0.0, "S": -8.0}

# Distribución de tamaños por división
# Formato por grupo: lista de "G"/"M"/"S" en orden
def _size_pattern(div: int, group_idx: int) -> list[str]:
    """
    Devuelve la lista de tamaños para los equipos de un grupo dado.
    El orden es: grandes primero, medianos después, pequeños al final.
    Así los primeros equipos de cada lista tienen mejor rating.
    """
    patterns = {
        # 1 grupo de 10: 3G 4M 3S
        1: ["G","G","G","M","M","M","M","S","S","S"],
        2: ["G","G","G","M","M","M","M","S","S","S"],
        # 2 grupos de 10: 3G 4M 3S cada uno (6G 7M 7S total — 1 extra M en grupo 1)
        3: {
            0: ["G","G","G","M","M","M","M","S","S","S"],
            1: ["G","G","G","M","M","M","S","S","S","S"],
        },
        # 3 grupos de 10: 3G 4M 3S (10G 10M 10S total — se reparte igual)
        4: {
            0: ["G","G","G","M","M","M","M","S","S","S"],
            1: ["G","G","G","M","M","M","M","S","S","S"],
            2: ["G","G","G","M","M","M","S","S","S","S"],
        },
        # 3 grupos de 20: 6G 8M 6S (20G 20M 20S total — repartir M sobrantes)
        5: {
            0: ["G","G","G","G","G","G","M","M","M","M","M","M","M","M","S","S","S","S","S","S"],
            1: ["G","G","G","G","G","G","M","M","M","M","M","M","M","M","S","S","S","S","S","S"],
            2: ["G","G","G","G","G","G","M","M","M","M","M","M","M","M","S","S","S","S","S","S"],
        },
        # 9 grupos de 18: 6G 6M 6S cada uno
        6: ["G","G","G","G","G","G","M","M","M","M","M","M","S","S","S","S","S","S"],
    }
    p = patterns[div]
    if isinstance(p, dict):
        return p[group_idx]
    return p

# Plantilla de 25: titulares (dorsales 1-11) + suplentes (12-25)
SQUAD_POSITIONS = [
    # --- Titulares (11) ---
    ("GK",  1), ("DEF", 2), ("DEF", 3), ("DEF", 4), ("DEF", 5),
    ("MID", 6), ("MID", 7), ("MID", 8), ("MID", 9),
    ("FWD",10), ("FWD",11),
    # --- Suplentes (14) ---
    ("GK", 12),
    ("DEF",13), ("DEF",14), ("DEF",15),
    ("MID",16), ("MID",17), ("MID",18), ("MID",19),
    ("FWD",20), ("FWD",21), ("FWD",22),
    ("MID",23), ("FWD",24), ("MID",25),  # comodines
]

# ─────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────

def noise(base: float, sd: float = 7.0) -> float:
    return round(max(25.0, min(97.0, base + random.gauss(0, sd))), 1)

def make_team(name: str, division: int, country: Country, size: str = "M") -> Team:
    ab, db = DIVISION_RATINGS[division]
    size_off = SIZE_OFFSET.get(size, 0.0)
    # Pequeña variación aleatoria adicional entre equipos del mismo tamaño
    team_offset = random.gauss(0, 3)
    return Team(
        country=country,
        name=name,
        short_name=None,
        attack=noise(ab + size_off + team_offset),
        defense=noise(db + size_off + team_offset),
        morale=50.0,
        is_active=True,
    )

def make_players(team: Team, division: int, *, region: str | None = None) -> list[Player]:
    region = region if region is not None else team.country.code
    used = set()
    ab, _ = DIVISION_RATINGS[division]
    players = []
    for i, (pos, dorsal) in enumerate(SQUAD_POSITIONS):
        is_titular = dorsal <= 11
        # Suplentes son ligeramente peores en overall
        sub_penalty = 0 if is_titular else random.uniform(3, 10)
        base = ab if pos == "FWD" else (ab - 8 if pos in ("GK", "DEF") else ab - 4)
        base -= sub_penalty
        first, last = generate_name(region, "M", used=used)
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
            stamina=noise(50 + (10 if not is_titular else 0)),  # suplentes mejor stamina
        ))
    return players

def make_season(competition: Competition, year: int) -> Season:
    return Season(
        competition=competition,
        name=str(year),
        start_date=datetime(year, 1, 18),
        end_date=datetime(year, 12, 14),
    )

def round_robin_fixture(teams: list[Team], season: Season,
                        start_date: datetime, n_legs: int = 2) -> list[Match]:
    """
    Genera fixture de round-robin con n_legs vueltas.
    n_legs=2 → ida+vuelta | n_legs=4 → ida+vuelta+2ª ida+2ª vuelta
    """
    matches = []
    n = len(teams)
    schedule = list(range(n))
    jornadas_por_vuelta = n - 1

    for leg in range(n_legs):
        fixed    = schedule[0]
        rotating = schedule[1:]
        es_vuelta = (leg % 2 == 1)
        for md in range(jornadas_por_vuelta):
            matchday = md + 1 + jornadas_por_vuelta * leg
            date     = start_date + timedelta(weeks=matchday - 1)
            pairs = [(fixed, rotating[-1])] + [
                (rotating[i], rotating[-(i + 2)]) for i in range(len(rotating) // 2)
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
                    notes=f"grupo_{getattr(season, '_group_tag', '')}",
                ))
            rotating = [rotating[-1]] + rotating[:-1]
    return matches

# ─────────────────────────────────────────
# SEED PRINCIPAL
# ─────────────────────────────────────────

def seed_johto(year: int = 2025, engine=None):
    engine  = engine or get_engine()
    init_db(engine)
    session = get_session(engine)

    print("🌱 Iniciando seed Johto...")

    # ── País ──────────────────────────────
    if session.query(Country).filter_by(code="JHT").first():
        session.close()
        raise ValueError("Johto ya existe; no se borrarán datos.")
    country = Country(name="Johto", code="JHT")
    session.add(country)
    session.flush()

    # ── Competiciones ─────────────────────
    # Ligas por división
    comps: dict[int, Competition] = {}
    for div in range(1, 7):
        c = Competition(
            country=country,
            name=f"Liga Johto — División {div}",
            short_name=f"Div{div}",
            type=CompetitionType.LEAGUE,
            division=div,
        )
        session.add(c)
        session.flush()
        comps[div] = c

    # Copa nacional
    copa = Competition(
        country=country,
        name="Copa Johto",
        short_name="Copa JHT",
        type=CompetitionType.CUP,
        division=1,
    )
    session.add(copa)
    session.flush()

    print(f"  ✔ {len(comps) + 1} competiciones creadas")

    # ── Temporadas ────────────────────────
    seasons: dict[int, Season] = {}
    for div, comp in comps.items():
        s = make_season(comp, year)
        session.add(s)
        session.flush()
        seasons[div] = s

    copa_season = make_season(copa, year)
    session.add(copa_season)
    session.flush()

    # ── Equipos + jugadores ───────────────
    div_data = {
        1: (DIV1, [DIV1]),          # (lista_plana, grupos)
        2: (DIV2, [DIV2]),
        3: (DIV3, [DIV3[:10], DIV3[10:]]),
        4: (DIV4, [DIV4[:10], DIV4[10:20], DIV4[20:]]),
        5: (DIV5, [DIV5[:20], DIV5[20:40], DIV5[40:]]),
        6: (DIV6, [DIV6[i*18:(i+1)*18] for i in range(9)]),
    }

    all_teams:    dict[str, Team]       = {}   # name → Team
    group_teams:  dict[int, list[list]] = {}   # div → [[grupo1], [grupo2], ...]
    team_count, player_count = 0, 0

    for div, (flat, groups) in div_data.items():
        group_teams[div] = []
        for g_idx, group in enumerate(groups):
            g_teams = []
            pattern = _size_pattern(div, g_idx)
            for pos_in_group, name in enumerate(group):
                size = pattern[pos_in_group] if pos_in_group < len(pattern) else "M"
                t = make_team(name, div, country, size=size)
                session.add(t)
                session.flush()
                for p in make_players(t, div):
                    session.add(p)
                    player_count += 1
                all_teams[name] = t
                g_teams.append(t)
                team_count += 1
            group_teams[div].append(g_teams)

    session.flush()
    print(f"  ✔ {team_count} equipos creados con {player_count} jugadores")

    # ── TeamSeason + fixtures ─────────────
    match_count = 0
    start = datetime(year, 1, 18)

    for div, groups in group_teams.items():
        season = seasons[div]
        for g_idx, g_teams in enumerate(groups):
            for t in g_teams:
                ts = TeamSeason(team=t, season=season)
                session.add(ts)

            # Tag de grupo para las notas del partido
            for m in g_teams:
                pass  # solo para tracking interno

            # Div1 y Div2 (1 solo grupo) juegan 4 vueltas; el resto 2
            _n_legs = 4 if div in (1, 2, 3, 4) else 2
            matches = round_robin_fixture(g_teams, season, start, n_legs=_n_legs)
            # Guardar tag de grupo en notas para poder filtrar luego
            for m in matches:
                m.notes = f"div{div}_grupo{g_idx + 1}"
                session.add(m)
                match_count += 1

    session.flush()
    print(f"  ✔ {match_count} partidos de liga generados")

    from johto_catalog import apply_catalog
    apply_catalog(session,fresh=True)

    # ── Copa Johto: ronda de 64 ───────────
    # Cuota por división: Div1=10, Div2=10, Div3=10, Div4=10, Div5=12, Div6=12 → 64
    copa_quotas = {1: 10, 2: 10, 3: 10, 4: 10, 5: 12, 6: 12}
    copa_reps: list[Team] = []
    seen_ids: set[int] = set()

    for div, quota in copa_quotas.items():
        added = 0
        for g in group_teams[div]:
            for t in g:
                if added >= quota:
                    break
                if t.id not in seen_ids and not t.parent_team_id:
                    copa_reps.append(t)
                    seen_ids.add(t.id)
                    added += 1
            if added >= quota:
                break

    # Garantizar número par
    if len(copa_reps) % 2 != 0:
        copa_reps = copa_reps[:-1]

    random.shuffle(copa_reps)

    copa_matches = []
    for i in range(0, len(copa_reps), 2):
        session.add(TeamSeason(team=copa_reps[i],     season=copa_season))
        session.add(TeamSeason(team=copa_reps[i + 1], season=copa_season))
        m = Match(
            season=copa_season,
            home_team=copa_reps[i],
            away_team=copa_reps[i + 1],
            round=MatchRound.ROUND_OF_64,
            status=MatchStatus.SCHEDULED,
            scheduled_at=datetime(year, 3, 8),
            notes="copa_johto_r64",
        )
        session.add(m)
        copa_matches.append(m)

    session.flush()
    print(f"  ✔ Copa Johto: {len(copa_matches)} partidos (ronda de 64)")

    # ── Standings vacíos ──────────────────
    for div, groups in group_teams.items():
        season = seasons[div]
        for g_teams in groups:
            for t in g_teams:
                session.add(Standing(season=season, team=t))

    session.commit()
    from johto_reform import ensure
    ensure(session)

    print(f"\n✅ Seed completado → football_league.db")
    print(f"\n📊 Resumen Liga Johto {year}:")
    print(f"   • 6 divisiones + Copa Johto")
    print(f"   • {team_count} equipos  |  {player_count} jugadores")
    print(f"   • {match_count} partidos de liga  |  {len(copa_matches)} de copa")
    print(f"\n   Grupos por división:")
    for div, groups in group_teams.items():
        print(f"     Div{div}: {len(groups)} grupo(s) × {len(groups[0])} equipos = {len(groups)*len(groups[0])}")

    return sessions if False else session  # devuelve sesión para uso externo


if __name__ == "__main__":
    seed_johto().close()
