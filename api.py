"""
api.py — Backend FastAPI para la Liga Johto

Instalar: pip install fastapi uvicorn
Ejecutar: uvicorn api:app --reload
Abrir:    http://localhost:8000
"""

import os, sys, random
from pathlib import Path
from typing import Optional
from datetime import datetime

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Asegurar que el directorio de la liga está en el path
sys.path.insert(0, str(Path(__file__).parent))

from models import (
    get_engine, get_session, init_db,
    Country, Competition, Season, Team, Player, Match, Standing,
    TeamSeason, MatchEvent, CompetitionType, MatchStatus, MatchRound, EventType,
)
from simulator import LeagueRunner
from ui_theme import themed_page
from table_status import annotate
from season_manager import SeasonManager
from promotion_johto import JohtoPromotionEngine
from kanto_api import REGIONAL_WRITE_LOCK
from functools import wraps

def exclusive_write(fn):
    @wraps(fn)
    def guarded(*args, **kwargs):
        if not REGIONAL_WRITE_LOCK.acquire(blocking=False):
            raise HTTPException(409, "Hay otra operación en curso")
        try:
            return fn(*args, **kwargs)
        finally:
            REGIONAL_WRITE_LOCK.release()
    return guarded

DB_PATH   = "football_league.db"
DIV_GROUPS = {1: 1, 2: 1, 3: 2, 4: 3, 5: 3, 6: 9}

CUP_ROUND_SEQUENCE = [
    (MatchRound.ROUND_OF_64,  "Ronda de 64"),
    (MatchRound.ROUND_OF_32,  "Ronda de 32"),
    (MatchRound.ROUND_OF_16,  "Ronda de 16"),
    (MatchRound.QUARTERFINAL, "Cuartos de Final"),
    (MatchRound.SEMIFINAL,    "Semifinales"),
    (MatchRound.FINAL,        "Gran Final"),
]
CUP_DATES = {
    MatchRound.ROUND_OF_64:  (3,  8),
    MatchRound.ROUND_OF_32:  (4, 12),
    MatchRound.ROUND_OF_16:  (5, 10),
    MatchRound.QUARTERFINAL: (6,  7),
    MatchRound.SEMIFINAL:    (7,  5),
    MatchRound.FINAL:        (8,  2),
}

# ── Inicializar BD ────────────────────────────────────────────────
engine = get_engine()
init_db(engine)

def get_db():
    return get_session(engine)

import johto_reform
with get_db() as _db:
    johto_reform.ensure(_db)
    from johto_catalog import apply_catalog,repair_unplayed_cup
    if apply_catalog(_db):
        latest=johto_reform.latest_male(_db)
        if latest is not None:repair_unplayed_cup(_db,latest)
        _db.commit()
app = FastAPI(title="Ligas Pokémon — FIFP", version="1.17.0")

# ─────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────

def _group_tag_team_ids(session, season_id: int, tag: str) -> set[int]:
    return {
        r[0] for r in
        session.query(Match.home_team_id)
        .filter(Match.season_id == season_id, Match.notes.like(f"%{tag}%"))
        .distinct().all()
    }

def _standings_for_season(session, season_id: int):
    return (
        session.query(Standing)
        .filter_by(season_id=season_id)
        .order_by(Standing.position)
        .all()
    )

def _serialize_standing(st, local_pos: int) -> dict:
    return {
        "position": local_pos,
        "team_id":  st.team_id,
        "id": st.team_id,
        "name": st.team.short_name or st.team.name,
        "ga": st.goals_against,
        "reserve": st.team.parent_team_id is not None,
        "city": st.team.city,
        "team":     st.team.short_name or st.team.name,
        "played":   st.played,
        "won":      st.won,
        "drawn":    st.drawn,
        "lost":     st.lost,
        "gf":       st.goals_for,
        "gc":       st.goals_against,
        "gd":       st.goal_diff,
        "points":   st.points,
        "form":     st.form or "",
    }

def _get_season_ids(session, year: int) -> dict:
    mgr = SeasonManager(session)
    return mgr.get_season_ids(year)

def _available_years(session) -> list[int]:
    rows = (
        session.query(Season.name)
        .join(Competition)
        .filter(Competition.country.has(code="JHT"), Competition.type == CompetitionType.LEAGUE)
        .distinct()
        .all()
    )
    years = sorted({int(r[0]) for r in rows if r[0].isdigit()})
    return years

def _cup_season_for_year(session, year: int, gender: str = "M") -> Optional[Season]:
    return (
        session.query(Season)
        .join(Competition)
        .filter(
            Competition.country.has(code="JHT"),
            Competition.type == CompetitionType.CUP,
            Competition.gender == gender,
            Season.name == str(year),
        ).first()
    )

def _get_season_ids_f(session, year: int) -> dict:
    """Season IDs para la liga femenina."""
    year_str = str(year)
    ids = {}
    from johto_women import league_seasons
    ids.update({d:x.id for d,x in league_seasons(session,year).items()})
    # Copa femenina
    sc = (session.query(Season)
          .join(Competition)
          .filter(Competition.country.has(code="JHT"), Competition.gender == "F",
                  Competition.type == CompetitionType.CUP,
                  Season.name == year_str)
          .first())
    if sc:
        ids["copa"] = sc.id
    return ids

# ─────────────────────────────────────────────────────────────────
# HELPERS — PALMARÉS Y SUPERCOPA
# ─────────────────────────────────────────────────────────────────

def _league_champion(session, year: int, div: int = 1, gender: str = "M") -> Optional[Team]:
    """Devuelve el equipo en posición 1 de la liga del año dado."""
    ids = _get_season_ids_f(session, year) if gender == "F" else _get_season_ids(session, year)
    sid = ids.get(div)
    if not sid:
        return None
    st = (session.query(Standing)
          .filter_by(season_id=sid, position=1)
          .first())
    return st.team if st else None

def _copa_champion(session, year: int, gender: str = "M") -> Optional[Team]:
    """Devuelve el ganador de la final de copa del año dado."""
    copa_s = _cup_season_for_year(session, year, gender)
    if not copa_s:
        return None
    final = (session.query(Match)
             .filter_by(season_id=copa_s.id, round=MatchRound.FINAL,
                        status=MatchStatus.FINISHED)
             .first())
    if not final or final.home_score is None:
        return None
    if final.home_score > final.away_score:
        return final.home_team
    elif final.away_score > final.home_score:
        return final.away_team
    else:
        # penales
        if "|pen|" in (final.notes or ""):
            parts = final.notes.split("|pen|")[1].split("|")
            hp, ap = map(int, parts[0].split("-"))
            return final.home_team if hp > ap else final.away_team
    return None

def _copa_runner_up(session, year: int, gender: str = "M") -> Optional[Team]:
    """Devuelve el subcampeón de copa (perdedor de la final)."""
    copa_s = _cup_season_for_year(session, year, gender)
    if not copa_s:
        return None
    final = (session.query(Match)
             .filter_by(season_id=copa_s.id, round=MatchRound.FINAL,
                        status=MatchStatus.FINISHED)
             .first())
    if not final:
        return None
    champ = _copa_champion(session, year, gender)
    if not champ:
        return None
    return final.away_team if champ.id == final.home_team_id else final.home_team

def _supercopa_comp(session, gender: str = "M", create: bool = False) -> Optional[Competition]:
    """Obtiene (o crea si create=True) la competición Supercopa."""
    country = session.query(Country).filter_by(code="JHT").first()
    if not country:
        return None
    name = "Supercopa de Johto Femenina" if gender == "F" else "Supercopa de Johto"
    comp = session.query(Competition).filter_by(
        country_id=country.id, name=name
    ).first()
    if not comp and create:
        comp = Competition(
            country=country,
            name=name,
            short_name="SCJ" + ("F" if gender == "F" else ""),
            type=CompetitionType.SUPERCOPA,
            division=None,
            gender=gender,
            is_active=True,
        )
        session.add(comp)
        session.flush()
    return comp

def _palmares(session, team_id: int) -> dict:
    """
    Devuelve el palmarés de un equipo:
    ligas ganadas, copas ganadas, supercopas ganadas por año.
    """
    ligas, copas, supercopas = [], [], []

    # ── Ligas: posición 1 en standings de liga ──────────────────
    sts = (session.query(Standing)
           .filter_by(team_id=team_id, position=1)
           .join(Season).join(Competition)
           .filter(Competition.type == CompetitionType.LEAGUE)
           .all())
    for st in sts:
        ligas.append({
            "year":    st.season.name,
            "div":     st.season.competition.division,
            "gender":  st.season.competition.gender,
            "comp":    st.season.competition.name,
        })

    # ── Copas: ganador de la final ───────────────────────────────
    finals = (session.query(Match)
              .join(Season).join(Competition)
              .filter(
                  Competition.type == CompetitionType.CUP,
                  Match.round == MatchRound.FINAL,
                  Match.status == MatchStatus.FINISHED,
              ).all())
    for f in finals:
        champ_id = None
        if f.home_score > f.away_score:
            champ_id = f.home_team_id
        elif f.away_score > f.home_score:
            champ_id = f.away_team_id
        elif "|pen|" in (f.notes or ""):
            parts = f.notes.split("|pen|")[1].split("|")
            hp, ap = map(int, parts[0].split("-"))
            champ_id = f.home_team_id if hp > ap else f.away_team_id
        if champ_id == team_id:
            copas.append({
                "year":   f.season.name,
                "gender": f.season.competition.gender,
                "comp":   f.season.competition.name,
            })

    # ── Supercopas: ganador del partido de supercopa ─────────────
    sc_finals = (session.query(Match)
                 .join(Season).join(Competition)
                 .filter(
                     Competition.type == CompetitionType.SUPERCOPA,
                     Match.status == MatchStatus.FINISHED,
                 ).all())
    for f in sc_finals:
        champ_id = None
        if f.home_score > f.away_score:
            champ_id = f.home_team_id
        elif f.away_score > f.home_score:
            champ_id = f.away_team_id
        elif "|pen|" in (f.notes or ""):
            parts = f.notes.split("|pen|")[1].split("|")
            hp, ap = map(int, parts[0].split("-"))
            champ_id = f.home_team_id if hp > ap else f.away_team_id
        if champ_id == team_id:
            supercopas.append({
                "year":   f.season.name,
                "gender": f.season.competition.gender,
                "comp":   f.season.competition.name,
            })

    ligas.sort(key=lambda x: x["year"])
    copas.sort(key=lambda x: x["year"])
    supercopas.sort(key=lambda x: x["year"])
    return {"ligas": ligas, "copas": copas, "supercopas": supercopas}


# ─────────────────────────────────────────────────────────────────
# ENDPOINTS — META
# ─────────────────────────────────────────────────────────────────

@app.get("/api/status")
def status():
    session = get_db()
    try:
        years    = _available_years(session)
        n_teams  = session.query(Team).filter(Team.country.has(code="JHT")).count()
        seeded   = n_teams > 0
        seeded_f = session.query(Team).filter(Team.country.has(code="JHT"), Team.gender=="F").count() > 0
        from johto_women import division_sizes
        return {"ok": True, "female_divisions":division_sizes(session), "years": years, "teams": n_teams, "db": DB_PATH, "reform":johto_reform.config(session),
                "seeded": seeded, "seeded_f": seeded_f,
                "teams_m": session.query(Team).filter(Team.country.has(code="JHT"),Team.gender=="M",Team.is_active.is_(True)).count(),
                "teams_f": session.query(Team).filter(Team.country.has(code="JHT"),Team.gender=="F",Team.is_active.is_(True)).count(),
                "reserves_m": session.query(Team).filter(Team.country.has(code="JHT"),Team.gender=="M",Team.is_active.is_(True),Team.parent_team_id.isnot(None)).count()}
    finally:
        session.close()

class ReformRequest(BaseModel):
    year:int

@app.post("/api/reform")
@exclusive_write
def update_reform(req:ReformRequest):
    with get_db() as s:
        try:return johto_reform.reschedule(s,req.year)
        except ValueError as e:raise HTTPException(400,str(e))

@app.get("/api/years")
def years():
    session = get_db()
    try:
        from johto_women import division_sizes
        return {"years": _available_years(session),"female_divisions":division_sizes(session)}
    finally:
        session.close()

# ─────────────────────────────────────────────────────────────────
# ENDPOINTS — STANDINGS
# ─────────────────────────────────────────────────────────────────

@app.get("/api/standings/{year}/{div}")
def standings(year: int, div: int, gender: str = "M"):
    session = get_db()
    try:
        ids = _get_season_ids_f(session, year) if gender == "F" else _get_season_ids(session, year)
        sid = ids.get(div)
        if not sid:
            return {"year": year, "div": div, "groups": [], "empty": True}

        n_groups = 1 if gender=="F" else DIV_GROUPS.get(div, 1)
        groups = []

        p=johto_reform.phase(session,year) if gender=="M" else None
        if p is not None or gender=="F":
            ss=session.get(Season,sid)
            members={ts.team_id:ts for ts in ss.team_seasons}
            for g,rows in johto_reform.tables(session,ss).items():
                groups.append({"group":g,"label":f"Grupo {g}" if gender=="M" and len(johto_reform.capacity(p,div))>1 else "Tabla",
                    "standings":[dict(_serialize_standing(st,i+1),split_block=members[st.team_id].side) for i,st in enumerate(rows)]})
        elif n_groups == 1:
            sts = _standings_for_season(session, sid)
            groups.append({
                "group": 1,
                "label": "Tabla",
                "standings": [_serialize_standing(s, i+1) for i, s in enumerate(sts)],
            })
        else:
            all_sts = _standings_for_season(session, sid)
            for g in range(1, n_groups + 1):
                tag = f"div{div}_grupo{g}"
                ids_in_group = _group_tag_team_ids(session, sid, tag)
                grp_sts = [s for s in all_sts if s.team_id in ids_in_group]
                grp_sts.sort(key=lambda s: s.position or 9999)
                groups.append({
                    "group": g,
                    "label": f"Grupo {g}",
                    "standings": [_serialize_standing(s, i+1) for i, s in enumerate(grp_sts)],
                })

        finished=session.get(Season,sid).is_finished
        classification=annotate(session,"JHT",gender,year,div,{x["group"]:x["standings"] for x in groups},finished)
        return {"year": year, "div": div, "groups": groups, "finished":finished, "classification":classification}
    finally:
        session.close()

# ─────────────────────────────────────────────────────────────────
# ENDPOINTS — MATCHES
# ─────────────────────────────────────────────────────────────────

@app.get("/api/matches/{year}/{div}")
def matches(year: int, div: int, matchday: Optional[int] = None,
            status: Optional[str] = None, gender: str = "M"):
    session = get_db()
    try:
        ids = _get_season_ids_f(session, year) if gender == "F" else _get_season_ids(session, year)
        sid = ids.get(div)
        if not sid:
            return {"year": year, "div": div, "matches": [], "empty": True}

        q = session.query(Match).filter(
            Match.season_id == sid,
            Match.matchday.isnot(None),
        )
        if matchday:
            q = q.filter(Match.matchday == matchday)
        if status:
            q = q.filter(Match.status == status)
        q = q.order_by(Match.matchday, Match.id)

        from johto_catalog import rivalry
        result = []
        for m in q.all():
            result.append({
                "id":       m.id,
                "matchday": m.matchday,
                "home":     m.home_team.short_name or m.home_team.name,
                "away":     m.away_team.short_name or m.away_team.name,
                "home_id":  m.home_team_id,
                "away_id":  m.away_team_id,
                "home_score": m.home_score,
                "away_score": m.away_score,
                "status":   m.status.value,
                "group":    m.notes or "",
                "rivalry": rivalry(m.home_team,m.away_team),
            })
        return {"year": year, "div": div, "matches": result}
    finally:
        session.close()

from match_center import detail as match_center_detail, playoff_report, league_categories, category_fields

@app.get("/api/playoff-ties/{year}")
def johto_playoff_ties(year:int,gender: str="M"):
    with get_db() as session:return playoff_report(session,"JHT",year,gender)

@app.get("/api/match/{match_id}")
def match_detail(match_id: int):
    session = get_db()
    try:
        m = session.get(Match, match_id)
        if not m:
            raise HTTPException(404, "Partido no encontrado")
        return match_center_detail(m,session)
    finally:
        session.close()

# ─────────────────────────────────────────────────────────────────
# ENDPOINTS — COPA
# ─────────────────────────────────────────────────────────────────

@app.get("/api/copa/{year}")
def copa(year: int, gender: str = "M"):
    session = get_db()
    try:
        copa_s = _cup_season_for_year(session, year, gender)
        if not copa_s:
            return {"year": year, "rounds": [], "champion": None}

        from johto_catalog import rivalry
        rounds = []
        champion = None
        categories=league_categories(session,copa_s)
        rounds_sequence=([(MatchRound.ROUND_OF_128,"Ronda de 128")]+CUP_ROUND_SEQUENCE) if gender=="F" else CUP_ROUND_SEQUENCE
        for round_enum, round_name in rounds_sequence:
            ms = (
                session.query(Match)
                .filter(Match.season_id == copa_s.id, Match.round == round_enum)
                .order_by(Match.id)
                .all()
            )
            if not ms:
                continue
            round_matches = []
            for m in ms:
                # Determinar ganador si hay penales
                has_pen = "|pen|" in (m.notes or "")
                pen_data = None
                if has_pen:
                    parts = (m.notes or "").split("|pen|")[1].split("|")
                    sp = parts[0].split("-")
                    pen_data = {"home": int(sp[0]), "away": int(sp[1])}
                round_matches.append({
                    **category_fields(m,categories),
                    "id":         m.id,
                    "home":       m.home_team.short_name or m.home_team.name,
                    "away":       m.away_team.short_name or m.away_team.name,
                    "home_score": m.home_score,
                    "away_score": m.away_score,
                    "status":     m.status.value,
                    "penalties":  pen_data,
                    "rivalry": rivalry(m.home_team,m.away_team),
                })
            rounds.append({"round": round_name, "matches": round_matches})

            # Detectar campeón (único partido de final terminado)
            if round_enum == MatchRound.FINAL:
                for m in ms:
                    if m.status == MatchStatus.FINISHED and m.home_score is not None:
                        if m.home_score > m.away_score:
                            champion = m.home_team.short_name or m.home_team.name
                        elif m.away_score > m.home_score:
                            champion = m.away_team.short_name or m.away_team.name
                        else:
                            # Empate: buscar ganador de penales en notes
                            notes = m.notes or ""
                            if "|pen|" in notes:
                                parts = notes.split("|pen|")[1].split("|")
                                score_parts = parts[0].split("-")
                                hp, ap = int(score_parts[0]), int(score_parts[1])
                                if hp > ap:
                                    champion = m.home_team.short_name or m.home_team.name
                                else:
                                    champion = m.away_team.short_name or m.away_team.name
                            else:
                                champion = "—"

        return {"year": year, "rounds": rounds, "champion": champion}
    finally:
        session.close()

# ─────────────────────────────────────────────────────────────────
# ENDPOINTS — SUPERCOPA
# ─────────────────────────────────────────────────────────────────

@app.get("/api/supercopa/{year}")
def get_supercopa(year: int, gender: str = "M"):
    """Devuelve el partido de Supercopa del año dado (si existe)."""
    session = get_db()
    try:
        comp = _supercopa_comp(session, gender, create=False)
        season = None
        if comp:
            season = (session.query(Season)
                      .filter_by(competition_id=comp.id, name=str(year))
                      .first())
        if not season:
            # Intentar construir info de quién jugaría
            prev_year = year - 1
            liga_champ = _league_champion(session, prev_year, 1, gender)
            copa_champ = _copa_champion(session, prev_year, gender)
            if not liga_champ or not copa_champ:
                return {"year": year, "gender": gender, "match": None,
                        "pending": True, "reason": "Faltan datos de la temporada anterior"}
            same = liga_champ.id == copa_champ.id
            rival = _copa_runner_up(session, prev_year, gender) if same else copa_champ
            contender = liga_champ
            return {
                "year": year, "gender": gender, "match": None,
                "pending": True,
                "participants": {
                    "home": contender.short_name or contender.name,
                    "away": (rival.short_name or rival.name) if rival else "—",
                    "note": "Campeón Liga vs Subcampeón Copa (doblete)" if same
                            else "Campeón Liga vs Campeón Copa",
                }
            }
        match = session.query(Match).filter_by(season_id=season.id).first()
        if not match:
            return {"year": year, "gender": gender, "match": None, "pending": True,
                    "reason": "Partido aún no generado"}
        penalties = None
        if "|pen|" in (match.notes or ""):
            parts = match.notes.split("|pen|")[1].split("|")
            sp = parts[0].split("-")
            penalties = {"home": int(sp[0]), "away": int(sp[1]),
                         "home_seq": parts[1] if len(parts)>1 else "",
                         "away_seq": parts[2] if len(parts)>2 else ""}
        return {
            "year": year, "gender": gender, "pending": False,
            "match": {
                **category_fields(match,league_categories(session,season)),
                "id":         match.id,
                "home":       match.home_team.short_name or match.home_team.name,
                "away":       match.away_team.short_name or match.away_team.name,
                "home_id":    match.home_team_id,
                "away_id":    match.away_team_id,
                "home_score": match.home_score,
                "away_score": match.away_score,
                "status":     match.status.value,
                "penalties":  penalties,
                "note":       match.notes.split("|pen|")[0] if match.notes else "",
            }
        }
    finally:
        session.close()

class SupercopaSimRequest(BaseModel):
    year: int        # año en que SE JUEGA la supercopa (= temporada siguiente a la que la generó)
    gender: str = "M"

@app.post("/api/supercopa/simulate")
@exclusive_write
def simulate_supercopa(req: SupercopaSimRequest):
    return _simulate_supercopa(req, get_db)

def _simulate_supercopa(req, session_factory):
    """
    Crea y simula la Supercopa.
    Toma los campeones de la temporada anterior (req.year - 1).
    """
    session = session_factory()
    try:
        prev_year  = req.year - 1
        liga_champ = _league_champion(session, prev_year, 1, req.gender)
        copa_champ = _copa_champion(session, prev_year, req.gender)

        if not liga_champ:
            raise HTTPException(400, f"No hay campeón de liga de {prev_year}")
        if not copa_champ:
            raise HTTPException(400, f"No hay campeón de copa de {prev_year}")

        same = liga_champ.id == copa_champ.id
        if same:
            rival = _copa_runner_up(session, prev_year, req.gender)
            if not rival:
                raise HTTPException(400, "Doblete detectado pero no hay subcampeón de copa")
            note = "Campeón Liga vs Subcampeón Copa (doblete)"
        else:
            rival = copa_champ
            note = "Campeón Liga vs Campeón Copa"

        home_team = liga_champ
        away_team = rival

        # Crear competición y temporada
        comp   = _supercopa_comp(session, req.gender, create=True)
        season = (session.query(Season)
                  .filter_by(competition_id=comp.id, name=str(req.year))
                  .first())
        if not season:
            season = Season(
                competition=comp,
                name=str(req.year),
                start_date=datetime(req.year, 1, 10),
                end_date=datetime(req.year, 1, 10),
            )
            session.add(season)
            session.flush()

        # Verificar si ya existe el partido
        existing = session.query(Match).filter_by(season_id=season.id).first()
        if existing:
            raise HTTPException(409, f"La Supercopa {req.year} ya fue simulada")

        # Inscribir equipos en la temporada
        for t in (home_team, away_team):
            if not session.query(TeamSeason).filter_by(
                team_id=t.id, season_id=season.id
            ).first():
                session.add(TeamSeason(team=t, season=season))

        # Crear y simular partido
        match = Match(
            season=season,
            home_team=home_team,
            away_team=away_team,
            round=MatchRound.FINAL,
            status=MatchStatus.SCHEDULED,
            scheduled_at=datetime(req.year, 1, 10),
            notes=note,
        )
        session.add(match)
        session.flush()

        runner = LeagueRunner(session)
        runner.simulate_match(match, verbose=False)

        # Si empate, penales
        if match.home_score == match.away_score:
            _, pen_notes = _simulate_penalties(match)
            match.notes = (match.notes or "") + pen_notes

        season.is_finished = True
        season.is_finished = True
        session.commit()

        # Determinar ganador para respuesta
        winner_id = None
        if match.home_score > match.away_score:
            winner_id = match.home_team_id
        elif match.away_score > match.home_score:
            winner_id = match.away_team_id
        elif "|pen|" in (match.notes or ""):
            parts = match.notes.split("|pen|")[1].split("|")
            hp, ap = map(int, parts[0].split("-"))
            winner_id = match.home_team_id if hp > ap else match.away_team_id
        winner = session.get(Team, winner_id)

        return {
            "ok": True,
            "year": req.year,
            "gender": req.gender,
            "home":    home_team.short_name or home_team.name,
            "away":    away_team.short_name or away_team.name,
            "score":   f"{match.home_score}–{match.away_score}",
            "winner":  winner.short_name or winner.name if winner else "—",
            "note":    note,
            "match_id": match.id,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))
    finally:
        session.close()


# ─────────────────────────────────────────────────────────────────
# ENDPOINTS — EQUIPOS
# ─────────────────────────────────────────────────────────────────

@app.get("/api/johto/catalog")
def johto_catalog_list():
    from johto_catalog import BY_KEY
    with get_db() as s:
        teams=s.query(Team).filter(Team.country.has(code="JHT"),Team.gender=="M").order_by(Team.name).all()
        return {"teams":[{"id":t.id,"name":t.name,"city":t.city,"active":t.is_active,
            "reserve":bool(t.parent_team_id),"inspiration":BY_KEY.get(t.catalog_key,{}).get("inspiration") or ("Lugia" if t.name=="Lugia FC" else None),
            "project":BY_KEY.get(t.catalog_key,{}).get("situation")} for t in teams]}

@app.get("/api/team/{team_id}")
def team_profile(team_id: int):
    session = get_db()
    try:
        t = session.get(Team, team_id)
        if not t:
            raise HTTPException(404, "Equipo no encontrado")

        pos_order = {"GK": 0, "DEF": 1, "MID": 2, "FWD": 3}
        players = []
        for p in sorted([p for p in t.players if p.is_active],
                        key=lambda x: (0 if getattr(x, "is_titular", True) else 1,
                                       pos_order.get(x.position, 9),
                                       x.dorsal or 99)):
            players.append({
                "id":         p.id,
                "name":       p.full_name,
                "position":   p.position,
                "dorsal":     getattr(p, "dorsal", None),
                "is_titular": getattr(p, "is_titular", True),
                "overall":    round(p.overall, 1),
                "pace":       round(p.pace or 0, 1),
                "shooting":   round(p.shooting or 0, 1),
                "passing":    round(p.passing or 0, 1),
                "defending":  round(p.defending or 0, 1),
                "stamina":    round(p.stamina, 1) if getattr(p, "stamina", None) else None,
            })

        # Historial de divisiones por año
        history = []
        for ts in sorted(t.team_seasons, key=lambda x: x.season.name):
            comp = ts.season.competition
            if comp.type == CompetitionType.LEAGUE:
                history.append({
                    "year":       ts.season.name,
                    "division":   comp.division,
                    "promoted":   ts.is_promoted,
                    "relegated":  ts.is_relegated,
                })

        palmares = _palmares(session, team_id)
        from johto_catalog import profile
        return {
            "id":       t.id,
            "name":     t.name,
            "gender":   t.gender,
            "attack":   round(t.attack, 1),
            "defense":  round(t.defense, 1),
            "morale":   round(t.morale, 1),
            "players":  players,
            "history":  history,
            "palmares": palmares,
            "catalog": profile(session,t),
            "city": t.city,
        }
    finally:
        session.close()

@app.get("/api/teams/{year}/{div}")
def teams_in_div(year: int, div: int):
    session = get_db()
    try:
        ids = _get_season_ids(session, year)
        sid = ids.get(div)
        if not sid:
            return {"teams": [], "empty": True}
        tss = session.query(TeamSeason).filter_by(season_id=sid).all()
        return {
            "teams": [
                {"id": ts.team_id, "name": ts.team.short_name or ts.team.name}
                for ts in tss
            ]
        }
    finally:
        session.close()

# ─────────────────────────────────────────────────────────────────
# ENDPOINTS — GOLEADORES
# ─────────────────────────────────────────────────────────────────

@app.get("/api/scorers/{year}/{div}")
def top_scorers(year: int, div: int, top: int = 15, gender: str = "M"):
    session = get_db()
    try:
        from sqlalchemy import func
        ids = _get_season_ids_f(session, year) if gender == "F" else _get_season_ids(session, year)
        sid = ids.get(div)
        if not sid:
            return {"scorers": [], "empty": True}

        rows = (
            session.query(Player, Team, func.count(MatchEvent.id).label("goals"))
            .join(MatchEvent, MatchEvent.player_id == Player.id)
            .join(Match, Match.id == MatchEvent.match_id)
            .join(Team, Team.id == MatchEvent.team_id)
            .filter(
                Match.season_id == sid,
                MatchEvent.type.in_([EventType.GOAL, EventType.PENALTY]),
            )
            .group_by(Player.id, Team.id)
            .order_by(func.count(MatchEvent.id).desc())
            .limit(top)
            .all()
        )
        return {
            "scorers": [
                {
                    "rank":     i + 1,
                    "name":     p.full_name,
                    "team":     team.short_name or team.name,
                    "position": p.position,
                    "goals":    g,
                    "team_id":  team.id,
                }
                for i, (p, team, g) in enumerate(rows)
            ]
        }
    finally:
        session.close()

# ─────────────────────────────────────────────────────────────────
# ENDPOINTS — HISTORIAL ASCENSOS/DESCENSOS
# ─────────────────────────────────────────────────────────────────

@app.get("/api/movements/{year}")
def movements(year: int, gender: str = "M"):
    """
    Deduce ascensos/descensos comparando la división de cada equipo
    en `year` vs `year+1`. No depende de flags is_promoted/is_relegated.
    """
    session = get_db()
    try:
        next_year = str(year + 1)
        year_str  = str(year)

        # Mapa team_id -> division para el año actual
        div_now = {}
        tss_now = (
            session.query(TeamSeason)
            .join(Season).join(Competition)
            .filter(Season.name == year_str,
                    Competition.type == CompetitionType.LEAGUE,
                    Competition.country.has(code="JHT"), Competition.gender == gender)
            .all()
        )
        for ts in tss_now:
            div_now[ts.team_id] = ts.season.competition.division

        # Mapa team_id -> division para el año siguiente
        div_next = {}
        tss_next = (
            session.query(TeamSeason)
            .join(Season).join(Competition)
            .filter(Season.name == next_year,
                    Competition.type == CompetitionType.LEAGUE,
                    Competition.country.has(code="JHT"), Competition.gender == gender)
            .all()
        )
        for ts in tss_next:
            div_next[ts.team_id] = ts.season.competition.division

        if not div_next:
            return {"year": year, "promoted": [], "relegated": [],
                    "note": f"No hay datos para {next_year} aún"}

        promoted  = []
        relegated = []

        for team_id, d_now in div_now.items():
            d_nxt = div_next.get(team_id)
            if d_nxt is None:
                continue
            if d_nxt < d_now:   # subió de categoría
                team = session.get(Team, team_id)
                promoted.append({
                    "team":     team.short_name or team.name,
                    "team_id":  team_id,
                    "from_div": d_now,
                    "to_div":   d_nxt,
                    "division": d_now,
                })
            elif d_nxt > d_now:  # bajó de categoría
                team = session.get(Team, team_id)
                relegated.append({
                    "team":     team.short_name or team.name,
                    "team_id":  team_id,
                    "from_div": d_now,
                    "to_div":   d_nxt,
                    "division": d_now,
                })

        promoted.sort(key=lambda x: x["from_div"])
        relegated.sort(key=lambda x: x["from_div"])
        withdrawn=[{"id":tid,"name":session.get(Team,tid).name} for tid in div_now if tid not in div_next and session.get(Team,tid).parent_team_id]
        arrivals=[{"id":tid,"name":session.get(Team,tid).name} for tid in div_next if tid not in div_now and (session.get(Team,tid).catalog_key or "").startswith("JHT-NEW-")]
        return {"year": year, "promoted": promoted, "relegated": relegated,"withdrawn":withdrawn,"arrivals":arrivals}
    finally:
        session.close()

# ─────────────────────────────────────────────────────────────────
# ENDPOINTS — ACCIONES (simular)
# ─────────────────────────────────────────────────────────────────

class SimulateRequest(BaseModel):
    year:   int
    div:    Optional[int] = None   # None = todas las divisiones
    gender: str = "M"              # "M"=masculino "F"=femenino

simulation_log: list[str] = []
simulation_running: bool = False

def _simulate_penalties(match) -> tuple:
    """
    Simula una tanda de penales. Devuelve (equipo_ganador, notes_string).
    notes_string = "|pen|home_score-away_score|home_seq|away_seq"
    donde seq es cadena de 'G'(gol) o 'F'(fallo) para cada lanzador.
    """
    home, away = match.home_team, match.away_team
    # Prob de anotar basada en ataque (0.70-0.85)
    p_home = 0.70 + (home.attack / 100) * 0.15
    p_away = 0.70 + (away.attack / 100) * 0.15

    def take_5(p):
        return [random.random() < p for _ in range(5)]

    home_kicks = take_5(p_home)
    away_kicks = take_5(p_away)
    hg, ag = sum(home_kicks), sum(away_kicks)

    # Si empate después de 5, sudden death
    extra_h, extra_a = [], []
    while hg == ag:
        eh = random.random() < p_home
        ea = random.random() < p_away
        extra_h.append(eh); extra_a.append(ea)
        hg += eh; ag += ea
        if hg != ag:
            break

    all_home = home_kicks + extra_h
    all_away = away_kicks + extra_a
    total_hg  = sum(all_home)
    total_ag  = sum(all_away)

    winner = home if total_hg > total_ag else away

    home_seq = "".join("G" if k else "F" for k in all_home)
    away_seq = "".join("G" if k else "F" for k in all_away)
    notes = f"|pen|{total_hg}-{total_ag}|{home_seq}|{away_seq}"
    return winner, notes


def _do_simulate_copa(session, runner, year: int, gender: str = "M"):
    mgr = SeasonManager(session)
    if gender == "F":
        ids = _get_season_ids_f(session, year)
    else:
        from johto_catalog import repair_unplayed_cup
        repair_unplayed_cup(session,year)
        session.commit()
        ids = mgr.get_season_ids(year)
    copa_sid = ids.get("copa")
    if not copa_sid:
        return f"Sin Copa {'Femenina' if gender == 'F' else ''} para este año"

    from kanto import winner
    copa_season = session.get(Season, copa_sid)
    if gender=="F" and len(copa_season.team_seasons)>8:
        from johto_women import simulate_cup
        simulate_cup(session,runner,copa_season,_simulate_penalties)
        return "Copa femenina simulada."
    sequence = ([(MatchRound.QUARTERFINAL, 4, 5), (MatchRound.SEMIFINAL, 5, 10),
                 (MatchRound.FINAL, 6, 7)] if gender == "F" else
                [(r, *CUP_DATES[r]) for r, _ in CUP_ROUND_SEQUENCE])
    winners = None
    for round_enum, month, day in sequence:
        ms = session.query(Match).filter_by(season_id=copa_sid, round=round_enum).order_by(Match.id).all()
        if not ms:
            if not winners or len(winners) % 2:
                raise ValueError("Cuadro de Copa Johto incompleto")
            random.shuffle(winners)
            for i in range(0, len(winners), 2):
                session.add(Match(season=copa_season, home_team=winners[i], away_team=winners[i+1],
                                  round=round_enum, status=MatchStatus.SCHEDULED,
                                  scheduled_at=datetime(year, month, day),
                                  notes=f"copa_johto{'_f' if gender == 'F' else ''}"))
            session.flush()
            ms = session.query(Match).filter_by(season_id=copa_sid, round=round_enum).order_by(Match.id).all()
        if winners is not None:
            expected = sorted(t.id for t in winners)
            actual = sorted(t for m in ms for t in (m.home_team_id, m.away_team_id))
            if expected != actual:
                raise ValueError("Participantes inconsistentes en Copa Johto")
        winners = []
        for m in ms:
            if m.status == MatchStatus.SCHEDULED:
                runner.simulate_match(m, verbose=False)
                if m.home_score == m.away_score:
                    _, notes = _simulate_penalties(m)
                    m.notes = (m.notes or "") + notes
            w = winner(m)
            if m.status != MatchStatus.FINISHED or w is None:
                raise ValueError("Partido de Copa Johto sin ganador")
            winners.append(w)
        session.commit()
    if len(winners) != 1:
        raise ValueError("Final de Copa Johto inválida")
    copa_season.is_finished = True
    session.commit()
    return f"Copa simulada. Campeón: {winners[0].name}"


@app.post("/api/simulate")
def simulate(req: SimulateRequest, background_tasks: BackgroundTasks):
    global simulation_running, simulation_log
    if not REGIONAL_WRITE_LOCK.acquire(blocking=False):
        raise HTTPException(409, "Ya hay una operación en curso")

    simulation_log = []
    simulation_running = True

    def run():
        global simulation_running
        session = None
        try:
            session = get_db()
            runner  = LeagueRunner(session)
            mgr     = SeasonManager(session)

            if req.gender == "F":
                ids = _get_season_ids_f(session, req.year)
            else:
                ids = mgr.get_season_ids(req.year)
                mgr.generate_season_fixtures(req.year)
                ids = mgr.get_season_ids(req.year)

            divs = [req.div] if req.div else sorted(k for k in ids if isinstance(k,int))
            for div in divs:
                sid = ids.get(div)
                if not sid:
                    simulation_log.append(f"Sin season para Div{div} {req.year}")
                    continue
                simulation_log.append(f"Simulando División {div}...")
                runner.simulate_season(season_id=sid, verbose=False)
                simulation_log.append(f"División {div} completada ✓")

            if not req.div:
                label = "Copa Johto Femenina" if req.gender == "F" else "Copa Johto"
                simulation_log.append(f"Simulando {label}...")
                msg = _do_simulate_copa(session, runner, req.year, gender=req.gender)
                simulation_log.append(msg)

            simulation_log.append("✅ Simulación completada")
        except Exception as e:
            simulation_log.append(f"❌ Error: {str(e)}")
        finally:
            if session is not None:
                session.close()
            simulation_running = False
            REGIONAL_WRITE_LOCK.release()

    background_tasks.add_task(run)
    return {"message": "Simulación iniciada", "year": req.year}

@app.get("/api/simulate/status")
def simulate_status():
    return {"running": simulation_running, "log": simulation_log}

class ResolveRequest(BaseModel):
    year:      int
    next_year: int

@app.post("/api/resolve")
@exclusive_write
def resolve_season(req: ResolveRequest):
    session = get_db()
    try:
        promo  = JohtoPromotionEngine(session)
        report = promo.resolve(str(req.year), str(req.next_year))

        # Generar fixture del año siguiente
        mgr = SeasonManager(session)
        mgr.generate_season_fixtures(req.next_year)

        ups   = [m for m in report.movements if m.to_div < m.from_div]
        downs = [m for m in report.movements if m.to_div > m.from_div]
        return {
            "ok":        True,
            "promoted":  [{"team": m.team, "from": m.from_div, "to": m.to_div, "via": m.via} for m in ups],
            "relegated": [{"team": m.team, "from": m.from_div, "to": m.to_div, "via": m.via} for m in downs],
            "rosters":   report.next_rosters,
            "playoffs":  [{"label": p.label, "winner": p.winner, "legs": p.legs} for p in report.playoffs],
        }
    except Exception as e:
        raise HTTPException(400, str(e))
    finally:
        session.close()

class SeedRequest(BaseModel):
    year: int = 2025
    reset: bool = False

@app.post("/api/seed")
@exclusive_write
def seed(req: SeedRequest):
    try:
        global engine
        with get_db() as session:
            if session.query(Country).filter_by(code="JHT").first():
                raise HTTPException(409, "Johto ya existe; no se permite eliminar toda la base de datos.")
        from seed_johto import seed_johto
        seed_johto(year=req.year).close()

        session = get_db()
        mgr = SeasonManager(session)
        mgr.generate_season_fixtures(req.year)
        session.close()
        return {"ok": True, "message": f"Liga Johto {req.year} inicializada con 292 equipos"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))

@app.post("/api/seed_femenino")
@exclusive_write
def seed_femenino_endpoint(req: SeedRequest):
    try:
        from seed_femenino import seed_femenino
        result = seed_femenino(year=req.year)
        return {"ok": True, "message": f"Liga Johto Femenina {req.year} preparada · {len(result.get('divisions',{1:None}))} divisiones · {result.get('new_teams',0)} nuevas incorporaciones",
                "ids": result}
    except Exception as e:
        raise HTTPException(500, str(e))

# ─────────────────────────────────────────────────────────────────
# FRONTEND — servir index.html
# ─────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
def frontend():
    html_path = Path(__file__).parent / "index.html"
    if html_path.exists():
        return HTMLResponse(themed_page(html_path.read_text(encoding="utf-8"),"JHT"))
    return HTMLResponse("<h1>index.html no encontrado</h1>", status_code=404)


from fastapi.responses import FileResponse

@app.get("/assets/league-ui.js")
def league_ui_js():return FileResponse(Path(__file__).with_name("league-ui.js"),media_type="application/javascript")

@app.get("/assets/federation.css")
def federation_css():return FileResponse(Path(__file__).with_name("federation.css"),media_type="text/css")

@app.get("/assets/match-center.js")
def match_center_js():return FileResponse(Path(__file__).with_name("match-center.js"),media_type="application/javascript")

@app.get("/assets/match-center.css")
def match_center_css():return FileResponse(Path(__file__).with_name("match-center.css"),media_type="text/css")

from kanto_api import create_router
app.include_router(create_router(engine))

app.include_router(create_router(engine,"HON"))

app.include_router(create_router(engine,"SIN"))

app.include_router(create_router(engine,"TES"))

app.include_router(create_router(engine,"KAL"))
app.include_router(create_router(engine,"GAL"))
app.include_router(create_router(engine,"PAL"))

from alola_api import router_alola
app.include_router(router_alola(engine))

from fifp_api import router_fifp
app.include_router(router_fifp(engine, sys.modules[__name__]))

from management_api import router_management
app.include_router(router_management(engine))

from laboratory_api import router_laboratory
app.include_router(router_laboratory())
