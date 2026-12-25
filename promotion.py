"""
Football League System — Motor de Ascensos y Descensos
=======================================================

Lógica implementada (configurable por país/liga):

  DIVISIÓN 1 (10 equipos, doble vuelta = 18 jornadas)
  ┌─────────────────────────────────────────────────────┐
  │  Pos 1-6  → clasifican a playoff de título          │
  │  Pos 7-8  → salvados                                │
  │  Pos 9    → playoff de permanencia vs 2° de Div 2   │
  │  Pos 10   → descenso directo a Div 2                │
  └─────────────────────────────────────────────────────┘

  DIVISIÓN 2 (8 equipos, doble vuelta = 14 jornadas)
  ┌─────────────────────────────────────────────────────┐
  │  Pos 1    → ascenso directo a Div 1                 │
  │  Pos 2    → playoff de permanencia vs 9° de Div 1   │
  │  Pos 3-8  → se quedan en Div 2                      │
  └─────────────────────────────────────────────────────┘

  PLAYOFF DE PERMANENCIA (ida y vuelta)
  ┌─────────────────────────────────────────────────────┐
  │  Ganador global → juega en Div 1 la próxima temp.   │
  │  Perdedor       → juega en Div 2 la próxima temp.   │
  └─────────────────────────────────────────────────────┘

Uso:
    from promotion import PromotionEngine
    engine = PromotionEngine(session)

    # Ver estado al final de temporada
    report = engine.resolve_season(
        country_code="COL",
        season_name="2025",
        next_season_name="2026",
    )
    engine.print_report(report)
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from models import (
    Competition, Season, Team, TeamSeason, Match, MatchEvent, Standing,
    CompetitionType, MatchStatus, MatchRound,
    Country,
)
from simulator import MatchSimulator, LeagueRunner


# ─────────────────────────────────────────────────────────────────
# CONFIGURACIÓN POR DIVISIÓN
# ─────────────────────────────────────────────────────────────────

@dataclass
class DivisionRules:
    """Define cuántos equipos ascienden, descienden y van a playoff."""
    direct_promotion: int   = 0   # ascenso directo desde esta división
    playoff_promotion: int  = 0   # van a playoff de permanencia (ascenso)
    playoff_relegation: int = 0   # van a playoff de permanencia (descenso)
    direct_relegation: int  = 0   # descenso directo desde esta división
    # Ajuste de ratings al cambiar de división
    rating_boost_on_promotion: float = -5.0   # bajan un poco al subir
    rating_boost_on_relegation: float = +5.0  # suben un poco al bajar


# Reglas predeterminadas para el sistema colombiano de ejemplo
DEFAULT_RULES: dict[int, DivisionRules] = {
    1: DivisionRules(
        direct_promotion=0,
        playoff_promotion=0,
        playoff_relegation=1,   # 9° va a playoff
        direct_relegation=1,    # 10° desciende directo
    ),
    2: DivisionRules(
        direct_promotion=1,     # 1° asciende directo
        playoff_promotion=1,    # 2° va a playoff
        playoff_relegation=0,
        direct_relegation=0,
    ),
}


# ─────────────────────────────────────────────────────────────────
# DATACLASSES DE REPORTE
# ─────────────────────────────────────────────────────────────────

@dataclass
class TeamMovement:
    team_name:   str
    from_div:    int
    to_div:      int
    via:         str          # "direct" | "playoff_win" | "playoff_loss"
    final_pos:   int

@dataclass
class PlayoffResult:
    home_team: str
    away_team: str
    home_agg:  int
    away_agg:  int
    winner:    str
    loser:     str
    legs:      list[str]      # ["2-1", "0-0"]

@dataclass
class SeasonReport:
    season_name:  str
    next_season:  str
    champions:    list[tuple[str, int]]         # (nombre_liga, team_name)
    promoted:     list[TeamMovement]
    relegated:    list[TeamMovement]
    playoffs:     list[PlayoffResult]
    next_div1:    list[str]                     # equipos que jugarán Div1 next season
    next_div2:    list[str]


# ─────────────────────────────────────────────────────────────────
# MOTOR PRINCIPAL
# ─────────────────────────────────────────────────────────────────

class PromotionEngine:

    def __init__(self, session: Session, rules: dict[int, DivisionRules] | None = None):
        self.session = session
        self.rules   = rules or DEFAULT_RULES
        self.sim     = MatchSimulator()

    # ── Helpers ───────────────────────────────────────────────────

    def _get_season(self, competition_id: int, season_name: str) -> Season | None:
        return (
            self.session.query(Season)
            .filter_by(competition_id=competition_id, name=season_name)
            .first()
        )

    def _get_standings_ordered(self, season: Season) -> list[Standing]:
        return (
            self.session.query(Standing)
            .filter_by(season_id=season.id)
            .order_by(Standing.position)
            .all()
        )

    def _get_or_create_next_season(
        self, competition: Competition, next_name: str
    ) -> Season:
        existing = self._get_season(competition.id, next_name)
        if existing:
            return existing
        s = Season(
            competition=competition,
            name=next_name,
            start_date=datetime(int(next_name), 1, 17),
            end_date=datetime(int(next_name), 12, 14),
        )
        self.session.add(s)
        self.session.flush()
        return s

    def _adjust_ratings(self, team: Team, boost: float) -> None:
        team.attack  = max(20.0, min(99.0, team.attack  + boost))
        team.defense = max(20.0, min(99.0, team.defense + boost))
        team.morale  = 50.0   # reiniciar moral al cambiar de división

    # ── Playoff de permanencia (ida y vuelta) ─────────────────────

    def _simulate_playoff(
        self,
        div1_team: Team,
        div2_team: Team,
        playoff_date: datetime,
        next_season_div1: Season,
        next_season_div2: Season,
    ) -> PlayoffResult:
        """
        Partido de ida en campo del equipo de Div2 (local tiene ventaja de ascenso).
        Partido de vuelta en campo del equipo de Div1.
        Criterio de clasificación: goles agregados. En empate, clasifica el de Div1.
        """
        # Ida: div2 es local
        leg1 = Match(
            season=next_season_div1,   # se registra en la nueva temporada Div1
            home_team=div2_team,
            away_team=div1_team,
            round=MatchRound.PLAYOFF_ROUND,
            status=MatchStatus.SCHEDULED,
            scheduled_at=playoff_date,
            is_second_leg=False,
        )
        self.session.add(leg1)
        self.session.flush()

        result1 = self.sim.simulate(leg1, session=self.session)
        for ev in result1.events:
            self.session.add(MatchEvent(match_id=leg1.id, team_id=ev["team_id"],
                player_id=ev.get("player_id"), player_out_id=ev.get("player_out"),
                type=ev["type"], minute=ev["minute"]))
        leg1.home_score = result1.home_score
        leg1.away_score = result1.away_score
        leg1.status     = MatchStatus.FINISHED
        leg1.played_at  = playoff_date

        # Vuelta: div1 es local
        leg2 = Match(
            season=next_season_div1,
            home_team=div1_team,
            away_team=div2_team,
            round=MatchRound.PLAYOFF_ROUND,
            status=MatchStatus.SCHEDULED,
            scheduled_at=playoff_date + timedelta(days=7),
            is_second_leg=True,
            first_leg_match_id=leg1.id,
        )
        self.session.add(leg2)
        self.session.flush()

        result2 = self.sim.simulate(leg2, session=self.session)
        for ev in result2.events:
            self.session.add(MatchEvent(match_id=leg2.id, team_id=ev["team_id"],
                player_id=ev.get("player_id"), player_out_id=ev.get("player_out"),
                type=ev["type"], minute=ev["minute"]))
        leg2.home_score = result2.home_score
        leg2.away_score = result2.away_score
        leg2.status     = MatchStatus.FINISHED
        leg2.played_at  = playoff_date + timedelta(days=7)

        # Agregado: div1_team = away_leg1 + home_leg2
        div1_agg = result1.away_score + result2.home_score
        div2_agg = result1.home_score + result2.away_score

        # En empate clasifica el de Div1 (ventaja al equipo establecido)
        if div1_agg >= div2_agg:
            winner, loser = div1_team, div2_team
        else:
            winner, loser = div2_team, div1_team

        leg_strs = [
            f"{div2_team.short_name} {result1.home_score}-{result1.away_score} {div1_team.short_name}",
            f"{div1_team.short_name} {result2.home_score}-{result2.away_score} {div2_team.short_name}",
        ]

        return PlayoffResult(
            home_team=div1_team.short_name or div1_team.name,
            away_team=div2_team.short_name or div2_team.name,
            home_agg=div1_agg,
            away_agg=div2_agg,
            winner=winner.short_name or winner.name,
            loser=loser.short_name or loser.name,
            legs=leg_strs,
        )

    # ── Resolver temporada ────────────────────────────────────────

    def resolve_season(
        self,
        country_code: str,
        season_name: str,
        next_season_name: str,
    ) -> SeasonReport:
        """
        Punto de entrada principal.
        Determina ascensos/descensos, simula playoffs, y crea los TeamSeason
        para la próxima temporada.
        """
        session = self.session

        # ── Buscar país y competiciones ───────────────────────────
        country = session.query(Country).filter_by(code=country_code).first()
        if not country:
            raise ValueError(f"País '{country_code}' no encontrado.")

        league_comps: dict[int, Competition] = {}
        for comp in country.competitions:
            if comp.type == CompetitionType.LEAGUE and comp.division:
                league_comps[comp.division] = comp

        if 1 not in league_comps or 2 not in league_comps:
            raise ValueError("Se requieren competiciones de División 1 y División 2.")

        div1_comp = league_comps[1]
        div2_comp = league_comps[2]

        # ── Obtener temporadas actuales ───────────────────────────
        div1_season = self._get_season(div1_comp.id, season_name)
        div2_season = self._get_season(div2_comp.id, season_name)

        if not div1_season or not div2_season:
            raise ValueError(f"Temporada '{season_name}' no encontrada en una o ambas divisiones.")

        # Verificar que ambas temporadas estén terminadas
        for s in (div1_season, div2_season):
            pending = session.query(Match).filter(
                Match.season_id == s.id,
                Match.status == MatchStatus.SCHEDULED,
                Match.matchday.isnot(None),
            ).count()
            if pending > 0:
                raise RuntimeError(
                    f"La temporada '{s.competition.name} {s.name}' aún tiene "
                    f"{pending} partido(s) pendientes. Simula primero toda la temporada."
                )

        # ── Leer standings ────────────────────────────────────────
        div1_standings = self._get_standings_ordered(div1_season)
        div2_standings = self._get_standings_ordered(div2_season)

        rules1 = self.rules[1]
        rules2 = self.rules[2]

        n1 = len(div1_standings)
        n2 = len(div2_standings)

        # ── Campeones ─────────────────────────────────────────────
        champions: list[tuple[str, str]] = []
        if div1_standings:
            champions.append((div1_comp.name, div1_standings[0].team.short_name or div1_standings[0].team.name))
        if div2_standings:
            champions.append((div2_comp.name, div2_standings[0].team.short_name or div2_standings[0].team.name))

        # ── Clasificar equipos por destino ────────────────────────
        # Div1: los últimos N descienden directo, el penúltimo va a playoff
        direct_down_div1 = [
            st.team for st in div1_standings[n1 - rules1.direct_relegation:]
        ]
        playoff_down_div1 = [
            st.team for st in div1_standings[
                n1 - rules1.direct_relegation - rules1.playoff_relegation:
                n1 - rules1.direct_relegation
            ]
        ]
        safe_div1 = [
            st.team for st in div1_standings[:n1 - rules1.direct_relegation - rules1.playoff_relegation]
        ]

        # Div2: el primero asciende directo, el segundo va a playoff
        direct_up_div2 = [
            st.team for st in div2_standings[:rules2.direct_promotion]
        ]
        playoff_up_div2 = [
            st.team for st in div2_standings[
                rules2.direct_promotion:
                rules2.direct_promotion + rules2.playoff_promotion
            ]
        ]
        stay_div2 = [
            st.team for st in div2_standings[rules2.direct_promotion + rules2.playoff_promotion:]
        ]

        # ── Calcular posiciones finales para el reporte ───────────
        pos_map1 = {st.team_id: st.position for st in div1_standings}
        pos_map2 = {st.team_id: st.position for st in div2_standings}

        promoted:  list[TeamMovement] = []
        relegated: list[TeamMovement] = []
        playoffs:  list[PlayoffResult] = []

        # Ascenso directo Div2 → Div1
        for team in direct_up_div2:
            self._adjust_ratings(team, rules2.rating_boost_on_promotion)
            promoted.append(TeamMovement(
                team_name=team.short_name or team.name,
                from_div=2, to_div=1,
                via="direct",
                final_pos=pos_map2.get(team.id, 0),
            ))

        # Descenso directo Div1 → Div2
        for team in direct_down_div1:
            self._adjust_ratings(team, rules1.rating_boost_on_relegation)
            relegated.append(TeamMovement(
                team_name=team.short_name or team.name,
                from_div=1, to_div=2,
                via="direct",
                final_pos=pos_map1.get(team.id, 0),
            ))

        # ── Playoff(s) de permanencia ─────────────────────────────
        next_div1_season = self._get_or_create_next_season(div1_comp, next_season_name)
        next_div2_season = self._get_or_create_next_season(div2_comp, next_season_name)

        playoff_winners_to_div1: list[Team] = []
        playoff_losers_to_div2:  list[Team] = []

        playoff_date = datetime(int(season_name), 12, 20)

        for d1_team, d2_team in zip(playoff_down_div1, playoff_up_div2):
            pr = self._simulate_playoff(d1_team, d2_team, playoff_date, next_div1_season, next_div2_season)
            playoffs.append(pr)

            winner_team = d1_team if pr.winner == (d1_team.short_name or d1_team.name) else d2_team
            loser_team  = d1_team if pr.loser  == (d1_team.short_name or d1_team.name) else d2_team

            playoff_winners_to_div1.append(winner_team)
            playoff_losers_to_div2.append(loser_team)

            if winner_team.id == d2_team.id:
                # El de Div2 ganó → asciende
                self._adjust_ratings(d2_team, rules2.rating_boost_on_promotion)
                self._adjust_ratings(d1_team, rules1.rating_boost_on_relegation)
                promoted.append(TeamMovement(
                    team_name=d2_team.short_name or d2_team.name,
                    from_div=2, to_div=1, via="playoff_win",
                    final_pos=pos_map2.get(d2_team.id, 0),
                ))
                relegated.append(TeamMovement(
                    team_name=d1_team.short_name or d1_team.name,
                    from_div=1, to_div=2, via="playoff_loss",
                    final_pos=pos_map1.get(d1_team.id, 0),
                ))
            else:
                # El de Div1 se salvó
                promoted.append(TeamMovement(
                    team_name=d1_team.short_name or d1_team.name,
                    from_div=1, to_div=1, via="playoff_win",
                    final_pos=pos_map1.get(d1_team.id, 0),
                ))

        # ── Construir plantilla de la próxima temporada ───────────

        # Div1 next = safe_div1 + playoff_winners + direct_up_div2
        next_div1_teams = safe_div1 + playoff_winners_to_div1 + direct_up_div2
        # Div2 next = stay_div2 + playoff_losers + direct_down_div1
        next_div2_teams = stay_div2 + playoff_losers_to_div2 + direct_down_div1

        # Marcar TeamSeason actuales
        def mark_team_season(team: Team, season: Season, promoted_flag: bool, relegated_flag: bool):
            ts = session.query(TeamSeason).filter_by(team_id=team.id, season_id=season.id).first()
            if ts:
                ts.is_promoted = promoted_flag
                ts.is_relegated = relegated_flag

        for t in direct_up_div2:
            mark_team_season(t, div2_season, True, False)
        for t in direct_down_div1:
            mark_team_season(t, div1_season, False, True)

        # Crear TeamSeason para la próxima temporada
        def enroll(team: Team, season: Season):
            exists = session.query(TeamSeason).filter_by(team_id=team.id, season_id=season.id).first()
            if not exists:
                session.add(TeamSeason(team=team, season=season))

        for t in next_div1_teams:
            enroll(t, next_div1_season)
        for t in next_div2_teams:
            enroll(t, next_div2_season)

        session.commit()

        return SeasonReport(
            season_name=season_name,
            next_season=next_season_name,
            champions=champions,
            promoted=promoted,
            relegated=relegated,
            playoffs=playoffs,
            next_div1=[t.short_name or t.name for t in next_div1_teams],
            next_div2=[t.short_name or t.name for t in next_div2_teams],
        )

    # ── Imprimir reporte ──────────────────────────────────────────

    def print_report(self, report: SeasonReport) -> None:
        W = 70
        print(f"\n{'═'*W}")
        print(f"  CIERRE DE TEMPORADA {report.season_name}  →  Proyección {report.next_season}")
        print(f"{'═'*W}")

        # Campeones
        print(f"\n  🏆  CAMPEONES")
        for comp_name, team_name in report.champions:
            print(f"      {comp_name:<35} {team_name}")

        # Playoffs
        if report.playoffs:
            print(f"\n  ⚔️   PLAYOFF DE PERMANENCIA")
            for pr in report.playoffs:
                print(f"\n      {pr.home_team} vs {pr.away_team}")
                for leg in pr.legs:
                    print(f"        Partido: {leg}")
                agg_line = f"      Agregado: {pr.home_team} {pr.home_agg} – {pr.away_agg} {pr.away_team}"
                print(agg_line)
                print(f"      ✅  Clasifica: {pr.winner}   ❌  Baja: {pr.loser}")

        # Ascensos
        if report.promoted:
            print(f"\n  ⬆️   ASCENSOS")
            for m in report.promoted:
                if m.from_div == m.to_div:
                    tag = f"Div{m.from_div} → se salva vía playoff"
                else:
                    tag = f"Div{m.from_div} → Div{m.to_div}  ({'directo' if m.via == 'direct' else 'vía playoff'})"
                print(f"      {m.team_name:<25}  Pos.{m.final_pos:<3}  {tag}")

        # Descensos
        if report.relegated:
            print(f"\n  ⬇️   DESCENSOS")
            for m in report.relegated:
                tag = f"Div{m.from_div} → Div{m.to_div}  ({'directo' if m.via == 'direct' else 'vía playoff'})"
                print(f"      {m.team_name:<25}  Pos.{m.final_pos:<3}  {tag}")

        # Composición siguiente temporada
        print(f"\n  📋  DIVISIÓN 1 — Temporada {report.next_season}  ({len(report.next_div1)} equipos)")
        for name in report.next_div1:
            print(f"      • {name}")

        print(f"\n  📋  DIVISIÓN 2 — Temporada {report.next_season}  ({len(report.next_div2)} equipos)")
        for name in report.next_div2:
            print(f"      • {name}")

        print(f"\n{'═'*W}\n")
