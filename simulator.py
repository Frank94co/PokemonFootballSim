"""
Football League System — Simulador de partidos + Recálculo de standings

Módulos:
  • MatchSimulator  → genera resultado + eventos (goles, tarjetas) con Poisson
  • StandingsEngine → recalcula tabla tras cada partido o jornada completa
  • LeagueRunner    → orquesta la simulación de una jornada o temporada entera

Uso rápido:
    from simulator import LeagueRunner
    runner = LeagueRunner(session)
    runner.simulate_matchday(season_id=1, matchday=1)   # simula jornada 1
    runner.simulate_season(season_id=1)                  # simula toda la temporada
    runner.print_standings(season_id=1)                  # imprime la tabla
"""

import random
import math
import json
from match_lineups import choose, side_snapshot, player_snapshot
from datetime import datetime
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from models import (
    Match, MatchEvent, Standing, Team, Season,
    MatchStatus, EventType,
)


# ─────────────────────────────────────────────────────────────────
# CONSTANTES DE SIMULACIÓN
# ─────────────────────────────────────────────────────────────────

HOME_ADVANTAGE    = 1.15   # multiplicador para el local
BASE_GOALS        = 1.35   # media de goles base (calibrado a ~2.7 goles/partido)
MORALE_FACTOR     = 0.004  # cuánto pesa la moral en el rating efectivo
FORM_WINDOW       = 5      # últimos N partidos para calcular el form string

# Probabilidades de eventos por gol (suman <= 1.0)
P_OWN_GOAL        = 0.06
P_PENALTY         = 0.12

# Probabilidad base de tarjetas por partido
P_YELLOW_PER_TEAM = 0.55   # prob de que un equipo saque al menos 1 amarilla
P_RED_PER_TEAM    = 0.05   # prob de que un equipo saque una roja


# ─────────────────────────────────────────────────────────────────
# DATACLASSES
# ─────────────────────────────────────────────────────────────────

@dataclass
class MatchResult:
    match_id:    int
    home_score:  int
    away_score:  int
    home_name:   str
    away_name:   str
    matchday:    int | None
    events:      list[dict] = field(default_factory=list)

    @property
    def summary(self) -> str:
        return f"{self.home_name:25s} {self.home_score} – {self.away_score} {self.away_name}"


# ─────────────────────────────────────────────────────────────────
# SIMULADOR DE PARTIDO
# ─────────────────────────────────────────────────────────────────

class MatchSimulator:
    """
    Simula un partido usando distribución de Poisson.

    λ (goles esperados) se calcula así:
        λ_home = BASE_GOALS × HOME_ADVANTAGE × (ataque_home / defensa_away) × morale_mod_home
        λ_away = BASE_GOALS             × (ataque_away / defensa_home) × morale_mod_away

    Los ratings se normalizan a escala 0-1 para que el cociente sea estable.
    """

    def _effective_rating(self, attack: float, defense: float, morale: float) -> tuple[float, float]:
        """Convierte ratings 0-100 a escala 0-1 con ajuste de moral."""
        morale_mod = 1.0 + (morale - 50) * MORALE_FACTOR
        eff_attack  = (attack  / 100) * morale_mod
        eff_defense = (defense / 100) * morale_mod
        # Clamp para evitar valores absurdos
        return max(0.1, eff_attack), max(0.1, eff_defense)

    def _poisson_sample(self, lam: float) -> int:
        """Muestrea una distribución de Poisson (implementación directa sin numpy)."""
        # Algoritmo de Knuth
        L = math.exp(-lam)
        k, p = 0, 1.0
        while p > L:
            k += 1
            p *= random.random()
        return k - 1

    # ── SQUAD / CALLUP ───────────────────────────────────────────

    def _build_callup(self, team: Team, session) -> tuple[list, list]:
        """
        Selecciona convocatoria de 20 para el partido.
        - Ordena la plantilla: titulares (dorsal 1-11) primero, luego suplentes por overall DESC.
        - Si hay menos de 18 jugadores disponibles, completa con jugadores de filiales
          (equipos del mismo país con división inmediatamente inferior, gender igual).
        - Devuelve (once_inicial: list[Player], suplentes: list[Player])
          donde suplentes tiene hasta 9 jugadores.
        """
        all_players = sorted(
            [p for p in team.players if p.is_active],
            key=lambda p: (0 if getattr(p, 'is_titular', True) else 1, -(p.overall or 0))
        )

        # Completar con filiales si hacen falta
        if len(all_players) < 18 and session is not None:
            needed = 18 - len(all_players)
            try:
                from models import Team as TeamModel, Player as PlayerModel
                from sqlalchemy import func
                # Buscar equipos del mismo género en la misma country pero de otra plantilla
                filiales_q = (
                    session.query(PlayerModel)
                    .join(TeamModel, TeamModel.id == PlayerModel.team_id)
                    .filter(
                        TeamModel.country_id == team.country_id,
                        TeamModel.gender == team.gender,
                        TeamModel.parent_team_id == team.id,
                        PlayerModel.is_active == True,
                    )
                    .order_by(PlayerModel.overall.desc())
                    .limit(needed)
                    .all()
                )
                all_players += filiales_q
            except Exception:
                pass

        byid = {p.id:p for p in all_players}
        candidates = [dict(player_snapshot(p), overall=p.overall, starter=bool(p.is_titular)) for p in all_players]
        xi, bench = choose(candidates)
        return [byid[p["id"]] for p in xi], [byid[p["id"]] for p in bench]

    # ── SCORING / CARDS ─────────────────────────────────────────

    def _pick_scorer(self, players: list) -> object | None:
        """Elige un jugador ponderado por shooting."""
        if not players:
            return None
        weights = [
            p.shooting if p.position == "FWD"
            else (p.shooting * 0.5 if p.position == "MID" else p.shooting * 0.1)
            for p in players
        ]
        return random.choices(players, weights=[max(0.01, w) for w in weights], k=1)[0]

    def _unique_minute(self, used: set, lo: int = 1, hi: int = 90) -> int:
        m = random.randint(lo, hi)
        while m in used:
            m = random.randint(lo, hi)
        used.add(m)
        return m

    def _generate_goal_events(self, goals: int, scoring_team: Team,
                               conceding_team: Team, on_pitch: list,
                               on_pitch_opp: list, used_minutes: set) -> list[dict]:
        events = []
        for _ in range(goals):
            minute = self._unique_minute(used_minutes)
            current = on_pitch(minute) if callable(on_pitch) else on_pitch
            opponent = on_pitch_opp(minute) if callable(on_pitch_opp) else on_pitch_opp
            r = random.random()
            if r < P_OWN_GOAL:
                defenders = [p for p in opponent if p.position == "DEF"] or opponent
                scorer = random.choice(defenders) if defenders else None
                events.append({"type": EventType.OWN_GOAL, "team_id": scoring_team.id,
                                "player_id": scorer.id if scorer else None, "minute": minute})
            elif r < P_OWN_GOAL + P_PENALTY:
                fwds = [p for p in current if p.position in ("FWD", "MID")] or current
                scorer = self._pick_scorer(fwds)
                events.append({"type": EventType.PENALTY, "team_id": scoring_team.id,
                                "player_id": scorer.id if scorer else None, "minute": minute})
            else:
                scorer = self._pick_scorer(current)
                events.append({"type": EventType.GOAL, "team_id": scoring_team.id,
                                "player_id": scorer.id if scorer else None, "minute": minute})
        return events

    def _generate_card_events(self, team: Team, on_pitch, used_minutes: set,
                              changes: list, dismissals: list) -> list[dict]:
        events = []
        # Do not dismiss a player who is scheduled to leave later.
        if random.random() < P_RED_PER_TEAM:
            minute = self._unique_minute(used_minutes)
            pending_out = {e["player_out"] for e in changes if e["minute"] > minute}
            candidates = [p for p in on_pitch(minute) if p.position != "GK" and p.id not in pending_out]
            if candidates:
                p = random.choice(candidates)
                dismissal = {"type": EventType.RED_CARD, "team_id": team.id,
                             "player_id": p.id, "minute": minute}
                events.append(dismissal); dismissals.append(dismissal)
        if random.random() < P_YELLOW_PER_TEAM:
            n = random.choices([1, 2, 3], weights=[0.6, 0.3, 0.1])[0]
            booked = set()
            for _ in range(n):
                minute = self._unique_minute(used_minutes)
                candidates = [p for p in on_pitch(minute) if p.id not in booked]
                if candidates:
                    p = random.choice(candidates);booked.add(p.id)
                    events.append({"type": EventType.YELLOW_CARD, "team_id": team.id,
                                   "player_id": p.id, "minute": minute})
        return events

    def _generate_substitutions(self, team: Team, on_pitch: list,
                                 bench: list, used_minutes: set,
                                 max_subs: int = 5) -> tuple[list[dict], list]:
        """
        Genera hasta max_subs sustituciones para un equipo.
        - No se sustituye al portero salvo urgencia.
        - Los minutos se distribuyen entre el 45 y el 85.
        - Devuelve (eventos, on_pitch actualizado).
        """
        bench = [p for p in bench if p.position != "GK"]
        if not bench:
            return [], on_pitch

        n_subs = random.randint(2, max_subs)  # siempre al menos 2 cambios
        n_subs = min(n_subs, len(bench))

        # Candidatos a salir: outfield ordenados por menor overall primero
        outfield = sorted([p for p in on_pitch if p.position != "GK"],
                          key=lambda p: p.overall or 0)
        subs_in  = random.sample(bench, n_subs)

        # Minutos distribuidos: 2 en el 45-60, resto en 60-85
        sub_minutes = sorted([
            random.randint(45, 60) if i < 2 else random.randint(60, 85)
            for i in range(n_subs)
        ])

        events   = []
        pitch    = list(on_pitch)
        used_out = set()

        for i, (sub_in, minute) in enumerate(zip(subs_in, sub_minutes)):
            # Elegir quién sale: preferir peor overall del mismo puesto, si no el peor general
            same_pos = [p for p in outfield if p.position == sub_in.position
                        and p not in used_out]
            if not same_pos:
                same_pos = [p for p in outfield if p not in used_out]
            if not same_pos:
                break

            sub_out = same_pos[0]
            used_out.add(sub_out)

            # Asegurar minuto único
            while minute in used_minutes:
                minute += 1
            used_minutes.add(minute)

            events.append({
                "type":       EventType.SUBSTITUTION,
                "team_id":    team.id,
                "player_id":  sub_in.id,   # entra
                "player_out": sub_out.id,  # sale
                "minute":     minute,
            })

            # Actualizar pitch
            pitch = [p for p in pitch if p.id != sub_out.id]
            pitch.append(sub_in)

        return events, pitch

    # ── SIMULATE ────────────────────────────────────────────────

    def simulate(self, match: Match, session=None) -> MatchResult:
        """
        Simula un partido completo con plantillas de 25.
        Convocatoria de 20 (11+9), hasta 5 cambios con minuto exacto.
        """
        home, away = match.home_team, match.away_team

        # Convocatoria
        home_xi, home_bench = self._build_callup(home, session)
        away_xi, away_bench = self._build_callup(away, session)
        # Persist the real selection, including names and numbers before any transfer.
        # This also covers the legacy promotion paths which call simulate directly.
        match.lineup_payload = json.dumps([side_snapshot(home, home_xi, home_bench),
                                          side_snapshot(away, away_xi, away_bench)],
                                         ensure_ascii=False, separators=(",", ":"))

        # Rating efectivo basado en los 11 titulares
        def squad_rating(xi):
            if not xi: return 50.0, 50.0
            atk = sum(p.shooting or p.overall or 50 for p in xi) / len(xi)
            dfe = sum(p.defending or p.overall or 50 for p in xi) / len(xi)
            return atk, dfe

        ha, hd = self._effective_rating(home.attack, home.defense, home.morale)
        aa, ad = self._effective_rating(away.attack, away.defense, away.morale)

        lambda_home = BASE_GOALS * (1.0 if "|neutral|" in (match.notes or "") else HOME_ADVANTAGE) * (ha / ad)
        lambda_away = BASE_GOALS * (aa / hd)
        # Paldea femenina: la brecha de talento pesa más que en las ligas equilibradas.
        # Función continua del rating, no resultados prefijados ni arbitrajes manipulados.
        if home.country.code=="PAL" and home.gender=="F":
            gap=((home.attack+home.defense)-(away.attack+away.defense))/2
            factor=math.exp(max(-1.45,min(1.45,gap*.065)))
            lambda_home*=factor;lambda_away/=factor
        if home.country.code=="SIN" and home.city=="Puntaneva" and away.city!="Puntaneva" and "|neutral|" not in (match.notes or ""):
            lambda_home *= 1.06  # modest familiarity with artificial turf

        home_score = self._poisson_sample(lambda_home)
        away_score = self._poisson_sample(lambda_away)

        used_minutes: set[int] = set()
        events: list[dict] = []

        # Sustituciones — generan nuevo pitch
        sub_events_h, home_pitch = self._generate_substitutions(
            home, home_xi, home_bench, used_minutes)
        sub_events_a, away_pitch = self._generate_substitutions(
            away, away_xi, away_bench, used_minutes)
        events += sub_events_h
        events += sub_events_a

        # A scorer must have entered before the minute of the goal.
        def at_minute(xi, bench, changes, dismissals):
            byid = {p.id:p for p in xi + bench}
            def active(minute):
                ids = {p.id for p in xi}
                for event in changes:
                    if event["minute"] <= minute:
                        ids.discard(event["player_out"]); ids.add(event["player_id"])
                ids.difference_update(e["player_id"] for e in dismissals if e["minute"]<=minute)
                return [p for pid,p in byid.items() if pid in ids]
            return active
        home_red, away_red = [], []
        home_at = at_minute(home_xi, home_bench, sub_events_h, home_red)
        away_at = at_minute(away_xi, away_bench, sub_events_a, away_red)
        events += self._generate_card_events(home, home_at, used_minutes, sub_events_h, home_red)
        events += self._generate_card_events(away, away_at, used_minutes, sub_events_a, away_red)
        events += self._generate_goal_events(
            home_score, home, away, home_at, away_at, used_minutes)
        events += self._generate_goal_events(
            away_score, away, home, away_at, home_at, used_minutes)

        events.sort(key=lambda e: e["minute"])

        return MatchResult(
            match_id=match.id,
            home_score=home_score,
            away_score=away_score,
            home_name=home.short_name or home.name,
            away_name=away.short_name or away.name,
            matchday=match.matchday,
            events=events,
        )


# ─────────────────────────────────────────────────────────────────
# MOTOR DE STANDINGS
# ─────────────────────────────────────────────────────────────────

class StandingsEngine:
    """
    Recalcula la tabla de posiciones de una temporada desde cero
    a partir de todos los partidos FINISHED registrados en la BD.
    Estrategia: recalcular completo > actualizar incremental
    (más simple, idempotente, sin riesgo de inconsistencias).
    """

    def recalculate(self, session: Session, season_id: int) -> list[Standing]:
        # 1. Traer todos los partidos terminados de la temporada
        finished = (
            session.query(Match)
            .filter(
                Match.season_id == season_id,
                Match.status == MatchStatus.FINISHED,
                Match.matchday.isnot(None),   # solo liga, no copa
            )
            .all()
        )

        # 2. Acumular stats por equipo
        stats: dict[int, dict] = {}

        def get_or_init(team_id: int) -> dict:
            if team_id not in stats:
                stats[team_id] = {
                    "played": 0, "won": 0, "drawn": 0, "lost": 0,
                    "gf": 0, "ga": 0, "points": 0,
                    "results": [],   # 'W', 'D', 'L' cronológicamente
                }
            return stats[team_id]

        for m in sorted(finished, key=lambda x: (x.matchday or 0)):
            hs, as_ = m.home_score, m.away_score
            ht, at  = m.home_team_id, m.away_team_id
            h = get_or_init(ht)
            a = get_or_init(at)

            h["played"] += 1; a["played"] += 1
            h["gf"] += hs;    h["ga"] += as_
            a["gf"] += as_;   a["ga"] += hs

            if hs > as_:
                h["won"] += 1;   h["points"] += 3; h["results"].append("W")
                a["lost"] += 1;                     a["results"].append("L")
            elif hs < as_:
                a["won"] += 1;   a["points"] += 3; a["results"].append("W")
                h["lost"] += 1;                     h["results"].append("L")
            else:
                h["drawn"] += 1; h["points"] += 1; h["results"].append("D")
                a["drawn"] += 1; a["points"] += 1; a["results"].append("D")

        # 3. Ordenar: puntos → dif goles → goles a favor
        ranked = sorted(
            stats.items(),
            key=lambda x: (x[1]["points"], x[1]["gf"] - x[1]["ga"], x[1]["gf"]),
            reverse=True,
        )

        # 4. Upsert standings
        updated = []
        for pos, (team_id, s) in enumerate(ranked, start=1):
            standing = (
                session.query(Standing)
                .filter_by(season_id=season_id, team_id=team_id)
                .first()
            )
            if not standing:
                standing = Standing(season_id=season_id, team_id=team_id)
                session.add(standing)

            form_list = s["results"][-FORM_WINDOW:]
            standing.position      = pos
            standing.played        = s["played"]
            standing.won           = s["won"]
            standing.drawn         = s["drawn"]
            standing.lost          = s["lost"]
            standing.goals_for     = s["gf"]
            standing.goals_against = s["ga"]
            standing.goal_diff     = s["gf"] - s["ga"]
            standing.points        = s["points"]
            standing.form          = "".join(form_list)
            standing.updated_at    = datetime.utcnow()
            updated.append(standing)

        session.flush()
        return updated

    def _print_group(self, standings, group_label):
        print(f"\n  ┌{chr(9472)*68}┐")
        print(f"  │  {group_label:<66}│")
        print(f"  ├{chr(9472)*68}┤")
        print(f"  │  {'#':>2}  {'Equipo':<22} {'PJ':>3} {'G':>3} {'E':>3} {'P':>3} "
              f"{'GF':>4} {'GC':>4} {'DG':>4} {'Pts':>4}  {'Forma':<6}│")
        print(f"  ├{chr(9472)*68}┤")
        for local_pos, st in enumerate(standings, start=1):
            name = (st.team.short_name or st.team.name)[:22]
            form = (st.form or chr(9472))[:6]
            print(
                f"  │  {local_pos:>2}. {name:<22} {st.played:>3} {st.won:>3} "
                f"{st.drawn:>3} {st.lost:>3} {st.goals_for:>4} {st.goals_against:>4} "
                f"{st.goal_diff:>+4} {st.points:>4}  {form:<6}│"
            )
        print(f"  └{chr(9472)*68}┘")

    def print_table(self, session, season_id, title=""):
        standings = (
            session.query(Standing)
            .filter_by(season_id=season_id)
            .order_by(Standing.position)
            .all()
        )
        if not standings:
            print("  (sin datos aun)")
            return
        print(f"\n{'='*72}")
        print(f"  {title or f'Temporada #{season_id}'}")
        print(f"{'='*72}")
        self._print_group(standings, title or f"Temporada #{season_id}")
        print()

    def print_table_by_groups(self, session, season_id, title, div, n_groups):
        """Imprime una tabla separada por cada grupo usando nota 'div{n}_grupo{m}'."""
        print(f"\n{'='*72}")
        print(f"  {title}")
        print(f"{'='*72}")
        for g in range(1, n_groups + 1):
            tag = f"div{div}_grupo{g}"
            team_ids = {
                r[0] for r in
                session.query(Match.home_team_id)
                .filter(Match.season_id == season_id, Match.notes.like(f"%{tag}%"))
                .distinct().all()
            }
            group_st = sorted(
                [s for s in session.query(Standing).filter_by(season_id=season_id).all()
                 if s.team_id in team_ids],
                key=lambda s: s.position,
            )
            if group_st:
                self._print_group(group_st, f"Grupo {g}")
        print()



# ─────────────────────────────────────────────────────────────────
# ORQUESTADOR
# ─────────────────────────────────────────────────────────────────

class LeagueRunner:
    """
    Orquesta simulación + persistencia + recálculo de standings.

    Ejemplo de uso:
        engine = get_engine()
        session = get_session(engine)
        runner = LeagueRunner(session)

        runner.simulate_matchday(season_id=1, matchday=5)
        runner.simulate_season(season_id=1, verbose=True)
        runner.print_standings(season_id=1)
    """

    def __init__(self, session: Session):
        self.session  = session
        self.sim      = MatchSimulator()
        self.standings = StandingsEngine()

    # ── Simular un partido ────────────────────────────────────────
    def simulate_match(self, match: Match, verbose: bool = False) -> MatchResult:
        result = self.sim.simulate(match, session=self.session)

        # Persistir resultado
        match.home_score = result.home_score
        match.away_score = result.away_score
        match.status     = MatchStatus.FINISHED
        match.played_at  = datetime.utcnow()

        # Persistir eventos (player_out_id para sustituciones)
        for ev in result.events:
            self.session.add(MatchEvent(
                match_id=match.id,
                team_id=ev["team_id"],
                player_id=ev.get("player_id"),
                player_out_id=ev.get("player_out"),
                type=ev["type"],
                minute=ev["minute"],
            ))

        # Actualizar moral del equipo (±2 puntos, clampeado a 0-100)
        home, away = match.home_team, match.away_team
        if result.home_score > result.away_score:
            home.morale = min(100, home.morale + 2)
            away.morale = max(0,   away.morale - 2)
        elif result.home_score < result.away_score:
            away.morale = min(100, away.morale + 2)
            home.morale = max(0,   home.morale - 2)
        else:
            home.morale = min(100, home.morale + 0.5)
            away.morale = min(100, away.morale + 0.5)

        if verbose:
            print(f"    ⚽  {result.summary}")

        return result

    # ── Simular una jornada ───────────────────────────────────────
    def simulate_matchday(
        self,
        season_id: int,
        matchday: int,
        verbose: bool = True,
    ) -> list[MatchResult]:
        matches = (
            self.session.query(Match)
            .filter(
                Match.season_id == season_id,
                Match.matchday  == matchday,
                Match.status    == MatchStatus.SCHEDULED,
            )
            .all()
        )
        if not matches:
            if verbose:
                print(f"  Jornada {matchday}: sin partidos pendientes.")
            return []

        if verbose:
            print(f"\n  ── Jornada {matchday} ({'%d partido' % len(matches) if len(matches)==1 else '%d partidos' % len(matches)}) ──")

        results = [self.simulate_match(m, verbose=verbose) for m in matches]
        self.standings.recalculate(self.session, season_id)
        from johto_reform import enforce_positions
        enforce_positions(self.session,self.session.get(Season,season_id))
        self.session.commit()
        return results

    # ── Simular temporada completa ────────────────────────────────
    def simulate_season(
        self,
        season_id: int,
        verbose: bool = True,
        print_every_n: int = 5,
    ) -> None:
        season = self.session.get(Season, season_id)
        comp   = season.competition
        print(f"\n{'━'*70}")
        print(f"  SIMULANDO: {comp.name} — Temporada {season.name}")
        print(f"{'━'*70}")

        # Descubrir jornadas pendientes
        pending_days = (
            self.session.query(Match.matchday)
            .filter(
                Match.season_id == season_id,
                Match.matchday.isnot(None),
                Match.status == MatchStatus.SCHEDULED,
            )
            .distinct()
            .order_by(Match.matchday)
            .all()
        )

        from johto_reform import ensure_split,enforce_positions
        total_jornadas = len(pending_days)
        if total_jornadas == 0:
            if ensure_split(self.session,season):return self.simulate_season(season_id,verbose,print_every_n)
            regular = self.session.query(Match).filter(Match.season_id==season_id, Match.matchday.isnot(None))
            if not season.is_finished and regular.count() and not regular.filter(Match.status!=MatchStatus.FINISHED).count():
                enforce_positions(self.session,season)
                season.is_finished = True
                self.session.commit()
            print("  ✔ Temporada ya simulada.")
            return

        for i, (md,) in enumerate(pending_days):
            quiet = not verbose or (i % print_every_n != 0 and i != total_jornadas - 1)
            self.simulate_matchday(season_id, md, verbose=not quiet)

        if ensure_split(self.session,season):return self.simulate_season(season_id,verbose,print_every_n)
        enforce_positions(self.session,season)
        season.is_finished = True
        self.session.commit()
        print(f"\n  ✔ Temporada completada. {total_jornadas} jornadas simuladas.")

    # ── Imprimir tabla ────────────────────────────────────────────
    def print_standings(self, season_id: int) -> None:
        season = self.session.get(Season, season_id)
        title  = f"{season.competition.name} {season.name}"
        self.standings.print_table(self.session, season_id, title)

    def print_standings_by_groups(self, season_id: int, div: int, n_groups: int) -> None:
        season = self.session.get(Season, season_id)
        title  = f"{season.competition.name} {season.name}"
        self.standings.print_table_by_groups(
            self.session, season_id, title, div, n_groups
        )


    # ── Resumen de goleadores ─────────────────────────────────────
    def print_top_scorers(self, season_id: int, top_n: int = 10) -> None:
        from sqlalchemy import func
        from models import Player, MatchEvent

        rows = (
            self.session.query(Player, Team, func.count(MatchEvent.id).label("goals"))
            .join(MatchEvent, MatchEvent.player_id == Player.id)
            .join(Match, Match.id == MatchEvent.match_id)
            .join(Team, Team.id == MatchEvent.team_id)
            .filter(
                Match.season_id == season_id,
                MatchEvent.type.in_([EventType.GOAL, EventType.PENALTY]),
            )
            .group_by(Player.id,Team.id)
            .order_by(func.count(MatchEvent.id).desc())
            .limit(top_n)
            .all()
        )
        print(f"\n  {'─'*40}")
        print(f"  🏆 Top {top_n} goleadores — Temporada #{season_id}")
        print(f"  {'─'*40}")
        for rank, (player, team, goals) in enumerate(rows, 1):
            print(f"  {rank:>2}. {player.full_name:<22} {(team.short_name or team.name):<12} {goals} goles")
        print()
