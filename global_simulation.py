"""Coordinación de una temporada de las nueve federaciones, sin reiniciar resultados."""
from threading import Lock
from models import Country, Competition, CompetitionType, Season, Match, MatchStatus, get_session
from simulator import LeagueRunner
from season_manager import SeasonManager
from promotion_johto import JohtoPromotionEngine
from seed_johto import seed_johto
from seed_femenino import seed_femenino
import kanto
import alola
import fifp

REGIONS = ("JHT", "KNT", "HON", "SIN", "TES", "KAL", "ALO", "GAL", "PAL")
GENDERS = ("M", "F")
LABEL = {"M": "Masculina", "F": "Femenina"}


def league_years(s, region, gender):
    return {int(name) for (name,) in s.query(Season.name).join(Competition)
            .filter(Competition.country.has(code=region), Competition.gender==gender,
                    Competition.type==CompetitionType.LEAGUE).distinct() if name.isdigit()}


def international_plan(s, year):
    plan = []
    for g in GENDERS:
        for kind, interval in (("clubs", 1), ("worldcup", 4), ("nations", 2)):
            history = [p["year"] for p in fifp.records(s, kind, g)]
            if year in history:
                continue
            if not history or year == history[-1] + interval:
                plan.append((kind, g))
            elif year > history[-1] + interval or (kind == "clubs" and year < history[-1]):
                raise ValueError(f"FIFP {kind} {LABEL[g]}: falta la edición {history[-1]+interval if year>history[-1] else year}. Completa el historial primero.")
    return plan


def suggest_year(engine):
    with get_session(engine) as s:
        years = [max(ys) for c in REGIONS for g in GENDERS if (ys:=league_years(s,c,g))]
        # Use earliest current course among already initialized pyramids.
        return min(years) if years else 2025


def preflight(s, year):
    plan = international_plan(s, year+1)
    for c in REGIONS:
        for g in GENDERS:
            ys = league_years(s,c,g)
            if ys and year not in ys:
                raise ValueError(f"{fifp.REGIONS[c]} ({LABEL[g]}): no existe el curso {year}. Cursos disponibles: {', '.join(map(str,sorted(ys)))}.")
            if not ys and c!="JHT" and s.query(Country).filter_by(code=c).first():
                raise ValueError(f"{fifp.REGIONS[c]}: falta la rama {LABEL[g]} en una federación ya creada.")
    return plan


def finish_league(s, season):
    q = s.query(Match).filter(Match.season_id==season.id, Match.matchday.isnot(None))
    if not q.count():
        raise ValueError(f"{season.competition.name}: calendario vacío")
    if not season.is_finished:
        runner = LeagueRunner(s)
        runner.simulate_season(season.id, verbose=False)
        # Recovery after interruption between final matchday and finished flag.
        if not q.filter(Match.status!=MatchStatus.FINISHED).count():
            season.is_finished=True
            s.commit()
    if q.filter(Match.status!=MatchStatus.FINISHED).count():
        raise ValueError(f"{season.competition.name}: partidos pendientes")


def initialize(engine, c, year):
    with get_session(engine) as s:
        exists = s.query(Country).filter_by(code=c).first() is not None
        if c=="JHT":
            if not exists:
                # Seeds open their own sessions.
                s.close()
                seed_johto(year, engine=engine).close()
            if not league_years(s,c,"F"):
                s.close()
                seed_femenino(year, engine=engine)
        elif not exists:
            (alola.seed_alola(s, year) if c=="ALO" else kanto.seed_kanto(s, year,c))


def domestic(engine, johto, c, g, year, report):
    with get_session(engine) as s:
        if c=="ALO":
            alola.simulate_alola(s,year)
            if not all(x.is_finished for x in alola.alola_seasons(s,year).values()):
                raise ValueError("Alola: competiciones pendientes")
            return
        if c=="JHT":
            if g=="M":
                SeasonManager(s).generate_season_fixtures(year)
            ids=johto._get_season_ids(s,year) if g=="M" else johto._get_season_ids_f(s,year)
            # Johto has one female division and six male divisions.
            for d in (range(1,7) if g=="M" else (1,)):
                report(f"División {d}")
                finish_league(s,s.get(Season,ids[d]))
            report("Copa")
            johto._do_simulate_copa(s,LeagueRunner(s),year,g)
            # The legacy supercup adapter has its own session.
            if year-1 in league_years(s,c,g):
                existing=s.query(Season).join(Competition).filter(Competition.country.has(code=c),
                    Competition.gender==g,Competition.type==CompetitionType.SUPERCOPA,Season.name==str(year)).first()
                if not existing:
                    s.close()
                    report("Supercopa")
                    johto._simulate_supercopa(johto.SupercopaSimRequest(year=year,gender=g),lambda:get_session(engine))
                elif not any(m.status==MatchStatus.FINISHED and kanto.winner(m) for m in existing.matches):
                    raise ValueError("Supercopa Johto incompleta")
            return
        ss=kanto.seasons(s,year,g,c)
        for d in kanto.REGIONS[c].sizes[g]:
            report(f"División {d}")
            finish_league(s,ss[d])
        report("Copa y copas adicionales")
        kanto.simulate_cup(s,year,g,c)
        if year-1 in league_years(s,c,g):
            report("Supercopa")
            sc=kanto.supercup(s,year,g,c)
            if not sc.is_finished:raise ValueError("Supercopa incompleta")


def close_course(engine, c, g, year):
    with get_session(engine) as s:
        already = year+1 in league_years(s,c,g)
        if c=="ALO":
            if not already:alola.close_alola(s,year)
        elif c=="JHT":
            if g=="M":
                if not already:JohtoPromotionEngine(s).resolve(str(year),str(year+1))
                # The promotion engine commits enrolment before generating fixtures.
                SeasonManager(s).generate_season_fixtures(year+1)
            elif not already:
                s.close()
                seed_femenino(year+1, engine=engine)
        elif not already:
            kanto.resolve(s,year,g,c)


class GlobalJob:
    def __init__(self, engine, johto, write_lock):
        self.engine=engine
        self.johto=johto
        self.write_lock=write_lock
        self.lock=Lock()
        self.state={"status":"idle","running":False,"year":None,"done":0,"total":0,"phase":"","log":[],"error":None}

    def snapshot(self):
        with self.lock:
            return {**self.state,"log":list(self.state["log"])}

    def update(self, **changes):
        with self.lock:self.state.update(changes)

    def log(self, message):
        with self.lock:
            self.state["log"].append(message)
            self.state["log"]=self.state["log"][-150:]

    def start(self, year, seed, bg):
        if not self.write_lock.acquire(blocking=False):raise ValueError("Hay otra operación en curso")
        try:
            with get_session(self.engine) as s:
                plan=preflight(s,year)
            # 9 seeds, 17 domestic blocks (Alola both), N FIFP steps, 17 closures and 2 international windows.
            self.update(status="running",running=True,year=year,done=0,total=45+len(plan),
                        phase="Preparando",log=[],error=None)
            bg.add_task(self.run,year,seed,plan)
        except Exception:
            self.write_lock.release()
            raise
        return self.snapshot()

    def run(self,year,seed,plan):
        def step(label,fn):
            self.update(phase=label)
            self.log(label)
            fn()
            with self.lock:self.state["done"]+=1
        try:
            for c in REGIONS:
                step(f"{fifp.REGIONS[c]} · Preparación",lambda:initialize(self.engine,c,year))
            for c in REGIONS:
                for g in (("M",) if c=="ALO" else GENDERS):
                    title=f"{fifp.REGIONS[c]} · {'Ambas ramas' if c=='ALO' else LABEL[g]}"
                    def detail(msg):
                        self.update(phase=f"{title} · {msg}")
                    step(title,lambda:domestic(self.engine,self.johto,c,g,year,detail))
            labels={"clubs":"Clubes","worldcup":"Copa Mundial","nations":"Liga de Naciones"}
            for kind,g in plan:
                def international():
                    with get_session(self.engine) as s:fifp.run(s,kind,g,year+1,seed)
                step(f"FIFP · {labels[kind]} {LABEL[g]} {year+1}",international)
            for c in REGIONS:
                for g in (("M",) if c=="ALO" else GENDERS):
                    step(f"{fifp.REGIONS[c]} · Cierre {'ambas ramas' if c=='ALO' else LABEL[g]}",lambda:close_course(self.engine,c,g,year))
            from interregional_market import run_window
            for g in GENDERS:
                def market():
                    with get_session(self.engine) as s:
                        result=run_window(s,year,g)
                        s.commit()
                        self.log(f"Mercado {LABEL[g]}: {result.get('transfers',0)} traspasos, {result.get('free_signings',0)} libres" if result["state"]=="completed" else result.get("reason","Ventana no disponible"))
                step(f"Mercado interregional · {LABEL[g]}",market)
            self.update(status="completed",phase=f"Curso {year} completado · {year+1} preparado")
            self.log("Simulación global completada.")
        except Exception as e:
            message=getattr(e,"detail",None) or str(e) or type(e).__name__
            self.log(f"Error: {message}")
            self.update(status="error",error=message)
        finally:
            self.update(running=False)
            self.write_lock.release()
