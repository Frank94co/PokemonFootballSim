"""
promotion_johto.py — Motor de ascensos/descensos para la Liga Johto

Estrategia anti-duplicados: cada equipo recibe exactamente UN destino en
`destino: dict[int, int]` (team_id -> div_next). La función asignar() lanza
error inmediato si intenta asignar un equipo dos veces.

Cada división se procesa en UNA SOLA pasada por grupo, asignando todos los
roles (campeón, subcamp, medio, penúltimo, colista) de golpe.

Reglas:
  1↔2 : Primera baja 2 directos.
         Segunda: 1° sube directo, 2° playoff vs ganador subcamps Tercera.
  2↔3 : Segunda baja 3 directos.
         Tercera: campeón c/grupo sube directo (x2),
                  subcampeones hacen playoff -> 1 plaza más.
  3↔4 : Tercera: colista c/grupo baja directo (x2),
                  penúltimos hacen playoff -> 1 baja más.
         Cuarta: campeón c/grupo sube (x3).
  4↔5 : Cuarta: últimos 2 c/grupo bajan (x3 = 6).
         Quinta: top 2 c/grupo suben (x3 = 6).
  5↔6 : Quinta: últimos 3 c/grupo bajan (x3 = 9).
         Sexta: campeón c/grupo sube (x9).
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from models import (
    Competition, Season, Team, TeamSeason, Match, Standing,
    CompetitionType, MatchStatus, MatchRound, Country, MatchEvent,
)
from simulator import MatchSimulator


# -----------------------------------------------------------------
# DATACLASSES
# -----------------------------------------------------------------

@dataclass
class Movement:
    team:     str
    from_div: int
    to_div:   int
    via:      str
    pos:      int

@dataclass
class PlayoffSummary:
    label:  str
    team_a: str
    team_b: str
    agg_a:  int
    agg_b:  int
    winner: str
    legs:   list[str]

@dataclass
class JohtoSeasonReport:
    season:       str
    next_season:  str
    movements:    list[Movement]       = field(default_factory=list)
    playoffs:     list[PlayoffSummary] = field(default_factory=list)
    next_rosters: dict[int, list[str]] = field(default_factory=dict)


# -----------------------------------------------------------------
# HELPERS
# -----------------------------------------------------------------

def _get_season(session, comp_id, name):
    return session.query(Season).filter_by(competition_id=comp_id, name=name).first()

def _standings_season(session, season_id):
    return (
        session.query(Standing)
        .filter_by(season_id=season_id)
        .order_by(Standing.position)
        .all()
    )

def _group_st(session, season_id, group_tag):
    """Standings ordenados de los equipos de ese grupo."""
    ids = {
        r[0] for r in
        session.query(Match.home_team_id)
        .filter(Match.season_id == season_id, Match.notes.like(f"%{group_tag}%"))
        .distinct().all()
    }
    return sorted(
        [s for s in _standings_season(session, season_id) if s.team_id in ids],
        key=lambda s: s.position,
    )

def _check_complete(session, season):
    pending = (
        session.query(Match)
        .filter(
            Match.season_id == season.id,
            Match.status    == MatchStatus.SCHEDULED,
            Match.matchday.isnot(None),
        ).count()
    )
    if pending:
        raise RuntimeError(
            f"'{season.competition.name} {season.name}' tiene {pending} partido(s) pendientes."
        )

def _adjust(team, delta):
    team.attack  = max(20.0, min(97.0, team.attack  + delta))
    team.defense = max(20.0, min(97.0, team.defense + delta))
    team.morale  = 50.0

def _get_or_create_next_season(session, comp, name):
    s = session.query(Season).filter_by(competition_id=comp.id, name=name).first()
    if s:
        return s
    s = Season(
        competition=comp, name=name,
        start_date=datetime(int(name), 1, 17),
        end_date=datetime(int(name), 12, 14),
    )
    session.add(s); session.flush()
    return s


# -----------------------------------------------------------------
# PLAYOFF IDA Y VUELTA
# -----------------------------------------------------------------

def _playoff(session, sim, team_a, team_b, anchor_season, date, label, advantage="a"):
    """Ida: team_b local. Vuelta: team_a local. Devuelve (summary, winner)."""
    leg1 = Match(
        season=anchor_season, home_team=team_b, away_team=team_a,
        round=MatchRound.PLAYOFF_ROUND, status=MatchStatus.SCHEDULED,
        scheduled_at=date, notes=f"playoff_{label}",
    )
    session.add(leg1); session.flush()
    r1 = sim.simulate(leg1, session=session)
    for ev in r1.events:
        session.add(MatchEvent(match_id=leg1.id, team_id=ev["team_id"], player_id=ev.get("player_id"),
                               player_out_id=ev.get("player_out"), type=ev["type"], minute=ev["minute"]))
    leg1.home_score, leg1.away_score = r1.home_score, r1.away_score
    leg1.status = MatchStatus.FINISHED; leg1.played_at = date

    leg2 = Match(
        season=anchor_season, home_team=team_a, away_team=team_b,
        round=MatchRound.PLAYOFF_ROUND, status=MatchStatus.SCHEDULED,
        scheduled_at=date + timedelta(days=7), is_second_leg=True,
        first_leg_match_id=leg1.id, notes=f"playoff_{label}_vuelta",
    )
    session.add(leg2); session.flush()
    r2 = sim.simulate(leg2, session=session)
    for ev in r2.events:
        session.add(MatchEvent(match_id=leg2.id, team_id=ev["team_id"], player_id=ev.get("player_id"),
                               player_out_id=ev.get("player_out"), type=ev["type"], minute=ev["minute"]))
    leg2.home_score, leg2.away_score = r2.home_score, r2.away_score
    leg2.status = MatchStatus.FINISHED; leg2.played_at = date + timedelta(days=7)

    agg_a = r1.away_score + r2.home_score
    agg_b = r1.home_score + r2.away_score
    winner = (
        team_a if agg_a > agg_b else
        team_b if agg_b > agg_a else
        (team_a if advantage == "a" else team_b)
    )
    na, nb = team_a.short_name or team_a.name, team_b.short_name or team_b.name
    summ = PlayoffSummary(
        label=label, team_a=na, team_b=nb, agg_a=agg_a, agg_b=agg_b,
        winner=winner.short_name or winner.name,
        legs=[
            f"Ida:    {nb} {r1.home_score}-{r1.away_score} {na}",
            f"Vuelta: {na} {r2.home_score}-{r2.away_score} {nb}",
            f"Global: {na} {agg_a}-{agg_b} {nb}",
        ],
    )
    return summ, winner


# -----------------------------------------------------------------
# MOTOR PRINCIPAL
# -----------------------------------------------------------------

class JohtoPromotionEngine:

    def __init__(self, session):
        self.session = session
        self.sim     = MatchSimulator()

    def _comps(self):
        country = self.session.query(Country).filter_by(code="JHT").first()
        return {
            c.division: c
            for c in country.competitions
            if c.type == CompetitionType.LEAGUE and c.division and c.gender == "M"
        }

    def resolve(self, season_name, next_season_name):
        session = self.session
        comps   = self._comps()
        from johto_reform import ensure,phase
        ensure(session)
        if int(next_season_name)!=int(season_name)+1:
            raise ValueError("El cierre debe avanzar exactamente un año")
        if any(_get_season(session,c.id,next_season_name) for c in comps.values()):
            raise ValueError("El curso siguiente ya existe; no se sobrescribe")
        p=phase(session,int(season_name))
        if p is not None:
            return self.resolve_reformed(season_name,next_season_name,comps,p)
        report  = JohtoSeasonReport(season=season_name, next_season=next_season_name)

        seasons = {div: _get_season(session, comp.id, season_name) for div, comp in comps.items()}
        for div, s in seasons.items():
            if not s:
                raise ValueError(f"Temporada {season_name} no encontrada en Div{div}")
            _check_complete(session, s)

        next_seasons = {
            div: _get_or_create_next_season(session, comp, next_season_name)
            for div, comp in comps.items()
        }

        # Tabla de destinos: team_id -> div_next (cada equipo aparece UNA SOLA vez)
        destino: dict[int, int] = {}
        original_ratings={}

        def asignar(team, div_next, from_div, via, pos, delta=0.0):
            if team.id in destino:
                raise RuntimeError(
                    f"BUG: '{team.name}' asignado dos veces "
                    f"(Div{destino[team.id]} ya asignado, intenta Div{div_next})"
                )
            original_ratings[team.id]=(team.attack,team.defense,team.morale)
            destino[team.id] = div_next
            if delta != 0.0:
                _adjust(team, delta)
            if div_next != from_div:
                report.movements.append(
                    Movement(team.short_name or team.name, from_div, div_next, via, pos)
                )

        pdate = datetime(int(season_name), 12, 18)

        # ===========================================================
        # Div 5 <-> 6
        # Sexta:  campeon c/grupo (x9) -> Quinta
        # Quinta: ultimos 3 c/grupo (x3 = 9) -> Sexta
        #         top 2 c/grupo (x3 = 6) -> Cuarta  [se asignan en bloque 4<->5]
        #         resto (pos 3-17) -> se quedan
        # ===========================================================

        for g in range(1, 10):
            st = _group_st(session, seasons[6].id, f"div6_grupo{g}")
            if not st:
                continue
            asignar(st[0].team, 5, 6, "direct", 1, +4.0)   # campeon sube
            for s in st[1:]:
                asignar(s.team, 6, 6, "stays", s.position)  # resto se queda

        for g in range(1, 4):
            st = _group_st(session, seasons[5].id, f"div5_grupo{g}")
            if not st:
                continue
            # pos 1-2: suben a Cuarta (se asignan AQUI para tener una sola pasada)
            for s in st[:2]:
                asignar(s.team, 4, 5, "direct", s.position, +4.0)
            # pos 3 a len-3: se quedan en Quinta
            for s in st[2:-3]:
                asignar(s.team, 5, 5, "stays", s.position)
            # ultimos 3: bajan a Sexta
            for s in st[-3:]:
                asignar(s.team, 6, 5, "direct", s.position, -4.0)

        # ===========================================================
        # Div 4 <-> 5
        # Los ascendidos de Div5 ya estan asignados arriba.
        # Cuarta: pos 1 c/grupo -> Tercera
        #         pos 2 a len-2: se quedan
        #         ultimos 2: bajan a Quinta
        # ===========================================================

        for g in range(1, 4):
            st = _group_st(session, seasons[4].id, f"div4_grupo{g}")
            if not st:
                continue
            asignar(st[0].team, 3, 4, "direct", 1, +4.0)    # campeon sube
            for s in st[1:-2]:
                asignar(s.team, 4, 4, "stays", s.position)   # medio se queda
            for s in st[-2:]:
                asignar(s.team, 5, 4, "direct", s.position, -4.0)  # ultimos 2 bajan

        # ===========================================================
        # Div 3 (UNA SOLA PASADA por grupo — clave del fix)
        # Grupo de 10 equipos:
        #   pos 1  -> sube a Segunda (directo)
        #   pos 2  -> playoff subcampeones (pendiente)
        #   pos 3-8 -> se quedan en Tercera
        #   pos 9  -> playoff penultimos (pendiente)
        #   pos 10 -> baja a Cuarta (directo)
        # Los campeones de Cuarta (->Tercera) ya estan asignados arriba.
        # ===========================================================

        subcamps_3:   list[tuple[Team, int]] = []
        penultimos_3: list[tuple[Team, int]] = []

        for g in range(1, 3):
            st = _group_st(session, seasons[3].id, f"div3_grupo{g}")
            if not st:
                continue
            for idx, s in enumerate(st):
                t, pos = s.team, s.position
                if idx == 0:
                    asignar(t, 2, 3, "direct", pos, +5.0)        # campeon -> Segunda
                elif idx == 1:
                    subcamps_3.append((t, pos))                   # subcamp -> playoff
                elif idx == len(st) - 2:
                    penultimos_3.append((t, pos))                 # penultimo -> playoff
                elif idx == len(st) - 1:
                    asignar(t, 4, 3, "direct", pos, -4.0)         # colista -> Cuarta
                else:
                    asignar(t, 3, 3, "stays", pos)                # medio -> se queda

        # Playoff penultimos Div3 (1 baja extra)
        if len(penultimos_3) == 2:
            (ta, pa), (tb, pb) = penultimos_3
            summ, winner = _playoff(
                session, self.sim, ta, tb,
                seasons[3], pdate + timedelta(days=2),
                "pen_div3", advantage="a",
            )
            report.playoffs.append(summ)
            loser = tb if winner is ta else ta
            asignar(winner, 3, 3, "stays",        pa if winner is ta else pb)
            asignar(loser,  4, 3, "playoff_loss", pb if loser  is tb else pa, -4.0)

        # Playoff subcampeones Div3 (1 ascenso extra a Segunda)
        # IMPORTANTE: NO asignamos al ganador aqui — puede jugar otro playoff
        # contra el 2do de Segunda. Su destino final (Div1 o Div2) se decide alli.
        subcamp_ganador: Team | None = None
        subcamp_perdedor: Team | None = None
        subcamp_pos_g: int = 2
        subcamp_pos_p: int = 2
        if len(subcamps_3) == 2:
            (ta, pa), (tb, pb) = subcamps_3
            summ, winner = _playoff(
                session, self.sim, ta, tb,
                seasons[2], pdate + timedelta(days=4),
                "sub_div3_pro", advantage="a",
            )
            report.playoffs.append(summ)
            loser = tb if winner is ta else ta
            subcamp_ganador  = winner
            subcamp_perdedor = loser
            subcamp_pos_g = pa if winner is ta else pb
            subcamp_pos_p = pb if loser  is tb else pa
            asignar(loser, 3, 3, "stays", subcamp_pos_p)   # perdedor se queda en Div3

        # ===========================================================
        # Div 2
        # pos 1   -> Primera (directo)
        # pos 2   -> playoff vs subcamp_ganador  [AMBOS con destino pendiente]
        # pos 3-7 -> se quedan
        # pos 8-10 -> bajan a Tercera
        # ===========================================================

        st2 = _standings_season(session, seasons[2].id)
        lider2   = st2[0].team if st2 else None
        segundo2 = st2[1].team if len(st2) > 1 else None

        if lider2:
            asignar(lider2, 1, 2, "direct", 1, +5.0)

        for s in st2[2:-3]:
            asignar(s.team, 2, 2, "stays", s.position)
        for s in st2[-3:]:
            asignar(s.team, 3, 2, "direct", s.position, -5.0)

        # Playoff 2do Segunda vs ganador subcamps Tercera
        # Ambos tienen destino PENDIENTE — se asignan aqui segun resultado
        if segundo2 and subcamp_ganador:
            summ, winner = _playoff(
                session, self.sim, segundo2, subcamp_ganador,
                seasons[1], pdate + timedelta(days=6),
                "prom_2nd_1st", advantage="a",
            )
            report.playoffs.append(summ)
            loser = subcamp_ganador if winner is segundo2 else segundo2
            winner_from = 2 if winner is segundo2 else 3
            loser_from  = 3 if loser  is subcamp_ganador else 2
            loser_delta = -2.0 if loser is subcamp_ganador else 0.0
            asignar(winner, 1, winner_from, "playoff_win",  2, +5.0)
            asignar(loser,  2, loser_from,  "playoff_loss", 2, loser_delta)
        else:
            # Sin playoff: segundo2 se queda, subcamp_ganador sube a Div2
            if segundo2:
                asignar(segundo2, 2, 2, "stays", 2)
            if subcamp_ganador:
                asignar(subcamp_ganador, 2, 3, "playoff_win", subcamp_pos_g, +5.0)

        # ===========================================================
        # Div 1
        # ultimos 2 -> Segunda
        # resto     -> se quedan
        # Los ascendidos de Segunda ya estan asignados arriba.
        # ===========================================================

        st1 = _standings_season(session, seasons[1].id)
        for s in st1[:-2]:
            asignar(s.team, 1, 1, "stays", s.position)
        for s in st1[-2:]:
            asignar(s.team, 2, 1, "direct", s.position, -5.0)

        # ===========================================================
        # VERIFICACION: todos los equipos tienen destino
        # ===========================================================

        todos: set[int] = set()
        for div in range(1, 7):
            for s in _standings_season(session, seasons[div].id):
                todos.add(s.team_id)

        sin_destino = todos - set(destino.keys())
        if sin_destino:
            nombres = [session.get(Team, tid).name for tid in sin_destino]
            raise RuntimeError(f"Equipos sin destino: {nombres}")

        # ===========================================================
        # ENROLAMIENTO (sin duplicados posibles por construccion)
        # ===========================================================

        from johto_catalog import settle_reserves,develop
        from johto_reform import normalized,group_members
        from collections import defaultdict
        origin={};affinity={}
        for d,ss in seasons.items():
            gs=group_members(session,ss)
            for g,ts in gs.items():
                sts={r.team_id:r for r in ss.standings}
                for x in ts:
                    if x.team_id in sts:
                        origin[x.team_id]=(d,normalized(sts[x.team_id]))
                        affinity[x.team_id]=(g-.5)/len(gs)
        marks=defaultdict(list)
        before=dict(destino)
        if any(r["team"].parent_team_id for _,r in origin.values()):
            settle_reserves(session,destino,origin,affinity,marks,next_season_name)
            changed={tid for tid in before if destino.get(tid)!=before[tid]}
            if changed:
                names={origin[tid][1]["team"].short_name or origin[tid][1]["team"].name for tid in changed}
                report.movements=[m for m in report.movements if m.team not in names]
                for tid in changed:
                    old,r=origin[tid];d=destino.get(tid);t=r["team"]
                    t.attack,t.defense,t.morale=original_ratings[tid]
                    if d is not None and old!=d:
                        _adjust(t,4.0 if d<old else -4.0)
                        report.movements.append(Movement(t.short_name or t.name,old,d,"administrative",r["position"]))
        next_roster: dict[int, list[Team]] = {div: [] for div in range(1, 7)}
        for team_id, div_next in destino.items():
            team = session.get(Team, team_id)
            next_roster[div_next].append(team)
            develop(session,team,next_season_name,div_next)
            ns = next_seasons[div_next]
            if not session.query(TeamSeason).filter_by(
                team_id=team_id, season_id=ns.id
            ).first():
                session.add(TeamSeason(team=team, season=ns))

        from club_management import process_offseason
        process_offseason(session,"JHT","M",int(season_name))
        session.commit()

        report.next_rosters = {
            div: sorted(ts.team.short_name or ts.team.name for ts in session.query(TeamSeason).filter_by(season_id=next_seasons[div].id))
            for div in next_roster
        }

        print("\n  Equipos por division (proxima temporada):")
        for div in range(1, 7):
            print(f"    Div{div}: {len(next_roster[div])} equipos")

        return report

    def resolve_reformed(self,year,next_year,comps,p):
        from johto_reform import capacity,tables,normalized,plan,group_members,format_for
        from collections import Counter,defaultdict
        s=self.session
        seasons={d:_get_season(s,c.id,year) for d,c in comps.items()}
        groups={};origin={};affinity={}
        for d,ss in seasons.items():
            if not ss or not ss.is_finished:raise ValueError(f"Termina primero la División {d}")
            _check_complete(s,ss)
            gs=tables(s,ss)
            if [len(x) for x in gs.values()]!=capacity(p,d):raise ValueError(f"Composición incorrecta D{d}")
            groups[d]={g:[dict(normalized(st),position=i) for i,st in enumerate(rows,1)] for g,rows in gs.items()}
            for g,rows in groups[d].items():
                for r in rows:
                    origin[r["id"]]=(d,r)
                    affinity[r["id"]]=(g-.5)/len(gs)
        if len(origin)!=292:raise ValueError("Se esperan 292 clubes distintos")
        report=JohtoSeasonReport(year,next_year)
        last=max(m.scheduled_at for ss in seasons.values() for m in ss.matches if m.matchday is not None)
        start=last+timedelta(days=7)
        def decide(a,b,label,d,protect,stage):
            summary,w=_playoff(s,self.sim,a["team"],b["team"],seasons[d],start+timedelta(days=14*stage),label)
            report.playoffs.append(summary)
            return a if w.id==a["id"] else b
        dest,marks=plan(p,groups,decide)
        from johto_catalog import settle_reserves,develop
        settle_reserves(s,dest,origin,affinity,marks,next_year)
        np=min(p+1,5)
        if tuple(Counter(dest.values())[d] for d in range(1,7))!=tuple(sum(capacity(np,d)) for d in range(1,7)):
            raise ValueError("La composición de la reforma no cuadra")
        for d,c in comps.items():
            ns=_get_or_create_next_season(s,c,next_year)
            tids=sorted((tid for tid,v in dest.items() if v==d),key=lambda tid:(affinity[tid],tid))
            report.next_rosters[d]=[]
            offset=0
            for g,n in enumerate(capacity(np,d),1):
                for tid in tids[offset:offset+n]:
                    old,r=origin[tid];t=r["team"]
                    s.add(TeamSeason(team=t,season=ns,group_number=g))
                    develop(s,t,next_year,d)
                    report.next_rosters[d].append(t.short_name or t.name)
                    if old!=d:
                        via="direct" if any(k in ("up","down") for k,_ in marks[tid]) else "playoff_win" if d<old else "playoff_loss"
                        _adjust(t,4.0 if d<old else -4.0)
                        report.movements.append(Movement(t.short_name or t.name,old,d,via,r["position"]))
                offset+=n
        from club_management import process_offseason
        process_offseason(s,"JHT","M",int(year))
        from club_management import membership
        report.next_rosters={d:[] for d in comps}
        for tid,d in membership(s,"JHT","M",int(next_year)).items():
            t=s.get(Team,tid);report.next_rosters.setdefault(d,[]).append(t.short_name or t.name)
        s.commit()
        return report

    # -----------------------------------------------------------------
    def print_report(self, report):
        W = 72
        print(f"\n{'='*W}")
        print(f"  CIERRE TEMPORADA {report.season} -> {report.next_season} | Liga Johto")
        print(f"{'='*W}")

        if report.playoffs:
            print(f"\n  PLAYOFFS")
            for pl in report.playoffs:
                print(f"\n    [{pl.label}]  {pl.team_a} vs {pl.team_b}")
                for leg in pl.legs:
                    print(f"      {leg}")
                print(f"    Clasifica: {pl.winner}")

        ups   = [m for m in report.movements if m.to_div < m.from_div]
        downs = [m for m in report.movements if m.to_div > m.from_div]

        if ups:
            print(f"\n  ASCENSOS ({len(ups)})")
            for m in sorted(ups, key=lambda x: x.from_div):
                via = "directo" if m.via == "direct" else "via playoff"
                print(f"    {m.team:<30}  Div{m.from_div}->Div{m.to_div}  Pos.{m.pos}  [{via}]")

        if downs:
            print(f"\n  DESCENSOS ({len(downs)})")
            for m in sorted(downs, key=lambda x: x.from_div):
                via = "directo" if m.via == "direct" else "via playoff"
                print(f"    {m.team:<30}  Div{m.from_div}->Div{m.to_div}  Pos.{m.pos}  [{via}]")

        print(f"\n  COMPOSICION {report.next_season}")
        for div in range(1, 7):
            teams = report.next_rosters.get(div, [])
            print(f"\n    Division {div} ({len(teams)} equipos):")
            for i, name in enumerate(teams, 1):
                print(f"      {i:>3}. {name}")

        print(f"\n{'='*W}\n")
