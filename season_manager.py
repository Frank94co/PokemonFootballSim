"""
season_manager.py — Gestión del ciclo de temporadas

Responsabilidades:
  1. generate_season_fixtures(year)
       Lee los TeamSeason ya creados por resolve() y genera:
         - Partidos de liga (round-robin doble vuelta por grupo)
         - Standings vacíos
         - Ronda inicial de Copa (ronda de 64)

  2. run_full_cycle(start_year, n_seasons)
       Encadena N temporadas completas:
         seed → simular → ascensos → fixture siguiente → simular → ...

Uso típico:
    from season_manager import SeasonManager
    mgr = SeasonManager(session)
    mgr.generate_season_fixtures(2026)          # genera fixture para 2026
    runner.simulate_season(season_id=...)       # simula
    promo.resolve("2026", "2027")               # mueve equipos
    mgr.generate_season_fixtures(2027)          # genera fixture para 2027
    ...
"""

from __future__ import annotations
import random
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from models import (
    Competition, Season, Team, TeamSeason, Match, Standing,
    CompetitionType, MatchStatus, MatchRound, Country,
)

# Numero de grupos por division (fijo para Johto)
DIV_GROUPS = {1: 1, 2: 1, 3: 2, 4: 3, 5: 3, 6: 9}

# Cuotas de equipos por division para la Copa
COPA_QUOTAS = {1: 10, 2: 10, 3: 10, 4: 10, 5: 12, 6: 12}   # suma = 64


# ─────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────

def _round_robin(teams: list[Team], season: Season,
                 start_date: datetime, group_tag: str,
                 n_legs: int = 2) -> list[Match]:
    """
    Genera un fixture de round-robin con n_legs vueltas.
    Las vueltas impares son "ida" (local/visitante como en vuelta 1).
    Las vueltas pares son "vuelta" (local/visitante invertidos).
    n_legs=2 → ida+vuelta (estándar)
    n_legs=4 → ida+vuelta+segunda ida+segunda vuelta
    """
    matches = []
    n = len(teams)
    if n < 2:
        return matches

    schedule = list(range(n + n % 2))
    jornadas_por_vuelta = len(schedule) - 1

    for leg in range(n_legs):
        fixed    = schedule[0]
        rotating = schedule[1:]
        # En vueltas pares (0,2,4…) la vuelta base es "ida"; impares (1,3…) es "vuelta"
        es_vuelta = (leg % 2 == 1)
        for md in range(jornadas_por_vuelta):
            matchday = md + 1 + jornadas_por_vuelta * leg
            date     = start_date + timedelta(weeks=matchday - 1)
            pairs = [(fixed, rotating[-1])] + [
                (rotating[i], rotating[-(i + 2)])
                for i in range(len(rotating) // 2)
            ]
            for hi, ai in pairs:
                if hi>=n or ai>=n: continue  # bye in an odd-sized group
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
                    notes=group_tag,
                ))
            rotating = [rotating[-1]] + rotating[:-1]
    return matches


def _get_comps(session: Session, country_code: str) -> dict[int, Competition]:
    country = session.query(Country).filter_by(code=country_code).first()
    if not country:
        return {}
    return {
        c.division: c
        for c in country.competitions
        if c.type == CompetitionType.LEAGUE and c.division and c.gender == "M"
    }


def _get_copa_comp(session: Session, country_code: str) -> Competition | None:
    country = session.query(Country).filter_by(code=country_code).first()
    if not country:
        return None
    return next(
        (c for c in country.competitions if c.type == CompetitionType.CUP and c.gender == "M"),
        None
    )


# ─────────────────────────────────────────────────────────────────
# SEASON MANAGER
# ─────────────────────────────────────────────────────────────────

class SeasonManager:

    def __init__(self, session: Session, country_code: str = "JHT"):
        self.session      = session
        self.country_code = country_code

    def generate_season_fixtures(self, year: int) -> dict:
        """
        Para el año dado, lee los TeamSeason existentes y genera:
          - Partidos de liga por grupo (round-robin doble vuelta)
          - Standings vacíos
          - Copa: ronda de 64 con representantes de cada division

        Retorna un resumen {div: n_matches, 'copa': n_copa_matches}.
        """
        session = self.session
        year_str = str(year)
        comps = _get_comps(session, self.country_code)
        copa_comp = _get_copa_comp(session, self.country_code)

        from johto_reform import phase,capacity,format_for,group_members
        p=phase(session,year) if self.country_code=="JHT" else None
        start_date = datetime(year, 1, 18)
        summary = {}
        total_matches = 0

        # ── Liga: fixture por division y grupo ─────────────────────
        for div, comp in sorted(comps.items()):
            season = session.query(Season).filter_by(
                competition_id=comp.id, name=year_str
            ).first()
            if not season:
                print(f"  ⚠ No existe Season para Div{div} {year_str}, saltando.")
                continue

            # Verificar que no tenga partidos ya generados
            # Solo contar partidos de liga (matchday IS NOT NULL), no playoffs
            existing = session.query(Match).filter(
                Match.season_id == season.id,
                Match.matchday.isnot(None),
            ).count()
            if existing > 0:
                print(f"  ⚠ Div{div} {year_str} ya tiene {existing} partidos de liga, saltando.")
                summary[div] = existing
                continue

            # Leer equipos inscritos en esta temporada
            team_seasons = session.query(TeamSeason).filter_by(
                season_id=season.id
            ).all()
            enrolled = [ts.team for ts in team_seasons]

            if not enrolled:
                print(f"  ⚠ Div{div} {year_str} sin equipos inscritos.")
                continue

            # Distribuir en grupos (mismo orden que llegaron de resolve())
            n_groups = len(capacity(p,div)) if p is not None else DIV_GROUPS.get(div, 1)
            assigned=group_members(session,season) if p is not None and p>0 else None
            if assigned is not None and [len(x) for x in assigned.values()]!=capacity(p,div):
                raise ValueError(f"Grupos incorrectos de D{div} {year}")
            per_group = len(enrolled) // n_groups
            remainder = len(enrolled) % n_groups

            div_matches = 0
            for g in range(n_groups):
                start_idx = g * per_group + min(g, remainder)
                end_idx   = start_idx + per_group + (1 if g < remainder else 0)
                group_teams = [ts.team for ts in assigned[g+1]] if assigned is not None else enrolled[start_idx:end_idx]

                group_tag = f"div{div}_grupo{g + 1}"
                # Div1 y Div2 tienen 1 solo grupo de 10 → 4 vueltas
                legs = format_for(p,div)[0]
                matches = _round_robin(group_teams, season, start_date, group_tag, n_legs=legs)
                if p is not None and format_for(p,div)[1]:
                    # First two legs cancel. Orient the third round so every club
                    # starts the split with 16 or 17 home games, never 11 or 22.
                    rank={t.id:i for i,t in enumerate(group_teams)}
                    for m in matches:
                        if m.matchday<=22:continue
                        h,a=rank[m.home_team.id],rank[m.away_team.id]
                        delta=(a-h)%12
                        if delta>6 or (delta==6 and h>a):
                            m.home_team,m.away_team=m.away_team,m.home_team
                for m in matches:
                    session.add(m)
                div_matches += len(matches)

                # Standings vacíos
                for team in group_teams:
                    exists = session.query(Standing).filter_by(
                        season_id=season.id, team_id=team.id
                    ).first()
                    if not exists:
                        session.add(Standing(season=season, team=team))

            summary[div] = div_matches
            total_matches += div_matches
            print(f"  ✔ Div{div} {year_str}: {div_matches} partidos en {n_groups} grupo(s)")

        # ── Copa: ronda de 64 ──────────────────────────────────────
        copa_matches_count = 0
        if copa_comp:
            copa_season = session.query(Season).filter_by(
                competition_id=copa_comp.id, name=year_str
            ).first()

            # Crear copa season si no existe
            if not copa_season:
                copa_season = Season(
                    competition=copa_comp,
                    name=year_str,
                    start_date=datetime(year, 3, 1),
                    end_date=datetime(year, 8, 31),
                )
                session.add(copa_season)
                session.flush()

            existing_copa = session.query(Match).filter_by(
                season_id=copa_season.id
            ).count()

            if existing_copa == 0:
                # Recoger representantes por division
                copa_reps: list[Team] = []
                seen: set[int] = set()

                for div, quota in COPA_QUOTAS.items():
                    comp_div = comps.get(div)
                    if not comp_div:
                        continue
                    season_div = session.query(Season).filter_by(
                        competition_id=comp_div.id, name=year_str
                    ).first()
                    if not season_div:
                        continue
                    team_seasons = session.query(TeamSeason).filter_by(
                        season_id=season_div.id
                    ).all()
                    added = 0
                    for ts in team_seasons:
                        if added >= quota:
                            break
                        if ts.team_id not in seen and ts.team.is_active and not ts.team.parent_team_id:
                            copa_reps.append(ts.team)
                            seen.add(ts.team_id)
                            added += 1

                # Garantizar par
                if len(copa_reps) % 2 != 0:
                    copa_reps = copa_reps[:-1]

                random.shuffle(copa_reps)
                copa_date = datetime(year, 3, 8)

                for i in range(0, len(copa_reps), 2):
                    ha, ab = copa_reps[i], copa_reps[i + 1]
                    for t in (ha, ab):
                        if not session.query(TeamSeason).filter_by(
                            team_id=t.id, season_id=copa_season.id
                        ).first():
                            session.add(TeamSeason(team=t, season=copa_season))
                    session.add(Match(
                        season=copa_season,
                        home_team=ha, away_team=ab,
                        round=MatchRound.ROUND_OF_64,
                        status=MatchStatus.SCHEDULED,
                        scheduled_at=copa_date,
                        notes="copa_johto_r64",
                    ))
                    copa_matches_count += 1

                print(f"  ✔ Copa {year_str}: {copa_matches_count} partidos (ronda de 64)")
            else:
                print(f"  ⚠ Copa {year_str} ya tiene {existing_copa} partidos, saltando.")
                copa_matches_count = existing_copa

        summary["copa"] = copa_matches_count
        session.commit()
        print(f"  → Total partidos generados: {total_matches} de liga + {copa_matches_count} de copa")
        return summary

    def get_season_ids(self, year: int) -> dict:
        """
        Devuelve {div: season_id, 'copa': copa_season_id} para el año dado.
        Util para pasarle los IDs correctos a runner.simulate_season().
        """
        session  = self.session
        year_str = str(year)
        comps    = _get_comps(session, self.country_code)
        copa_comp = _get_copa_comp(session, self.country_code)

        ids = {}
        for div, comp in comps.items():
            s = session.query(Season).filter_by(
                competition_id=comp.id, name=year_str
            ).first()
            if s:
                ids[div] = s.id

        if copa_comp:
            s = session.query(Season).filter_by(
                competition_id=copa_comp.id, name=year_str
            ).first()
            if s:
                ids["copa"] = s.id

        return ids
