"""
Football League System - SQLAlchemy Models
Stack: SQLite (dev) → PostgreSQL (prod) via URL swap
"""

from datetime import datetime
import os
from sqlalchemy import inspect, text
from sqlalchemy import (
    create_engine, Column, Integer, String, Float,
    Boolean, DateTime, ForeignKey, Enum, Text, UniqueConstraint, CheckConstraint, Index
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker, deferred
import enum

Base = declarative_base()


# ─────────────────────────────────────────
# ENUMS
# ─────────────────────────────────────────

class CompetitionType(str, enum.Enum):
    LEAGUE     = "league"      # temporada regular con tabla
    CUP        = "cup"         # eliminatoria / copa nacional
    PLAYOFF    = "playoff"     # playoff de ascenso/descenso
    SUPERCOPA  = "supercopa"   # partido de Supercopa


class MatchStatus(str, enum.Enum):
    SCHEDULED  = "scheduled"
    IN_PROGRESS = "in_progress"
    FINISHED   = "finished"
    POSTPONED  = "postponed"
    CANCELLED  = "cancelled"


class MatchRound(str, enum.Enum):
    # Para copas
    ROUND_OF_128 = "round_of_128"
    ROUND_OF_64  = "round_of_64"
    ROUND_OF_32  = "round_of_32"
    ROUND_OF_16  = "round_of_16"
    QUARTERFINAL = "quarterfinal"
    SEMIFINAL    = "semifinal"
    FINAL        = "final"
    # Para ligas
    REGULAR      = "regular"
    PLAYOFF_ROUND = "playoff_round"


class EventType(str, enum.Enum):
    GOAL          = "goal"
    OWN_GOAL      = "own_goal"
    PENALTY       = "penalty"
    YELLOW_CARD   = "yellow_card"
    RED_CARD      = "red_card"
    SUBSTITUTION  = "substitution"


# ─────────────────────────────────────────
# COUNTRY
# ─────────────────────────────────────────

class Country(Base):
    __tablename__ = "countries"

    id         = Column(Integer, primary_key=True)
    name       = Column(String(100), nullable=False, unique=True)
    code       = Column(String(3), nullable=False, unique=True)   # ISO 3166 ej: COL, ESP, BRA
    created_at = Column(DateTime, default=datetime.utcnow)

    competitions = relationship("Competition", back_populates="country")
    teams        = relationship("Team", back_populates="country")

    def __repr__(self):
        return f"<Country {self.code}>"


# ─────────────────────────────────────────
# COMPETITION (Liga o Copa)
# ─────────────────────────────────────────

class Competition(Base):
    """
    Una competición es la entidad maestra: 'Primera División', 'Copa del Rey', etc.
    Puede tener múltiples temporadas (Season).
    """
    __tablename__ = "competitions"

    id         = Column(Integer, primary_key=True)
    country_id = Column(Integer, ForeignKey("countries.id"), nullable=False)
    name       = Column(String(150), nullable=False)
    short_name = Column(String(50))
    type       = Column(Enum(CompetitionType), nullable=False, default=CompetitionType.LEAGUE)
    division   = Column(Integer, default=1)   # 1=primera, 2=segunda, etc. NULL para copas
    gender     = Column(String(1), nullable=False, default="M")  # "M"=masculino "F"=femenino
    is_active  = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    country = relationship("Country", back_populates="competitions")
    seasons = relationship("Season", back_populates="competition")

    __table_args__ = (
        UniqueConstraint("country_id", "name", name="uq_competition_country_name"),
        CheckConstraint("division >= 1", name="ck_division_positive"),
    )

    def __repr__(self):
        return f"<Competition {self.name} ({self.type})>"


# ─────────────────────────────────────────
# SEASON
# ─────────────────────────────────────────

class Season(Base):
    """
    Instancia anual de una competición. Ej: 'Primera División 2024-2025'.
    """
    __tablename__ = "seasons"

    id             = Column(Integer, primary_key=True)
    competition_id = Column(Integer, ForeignKey("competitions.id"), nullable=False)
    name           = Column(String(20), nullable=False)   # ej: "2024-2025"
    start_date     = Column(DateTime)
    end_date       = Column(DateTime)
    is_finished    = Column(Boolean, default=False)
    created_at     = Column(DateTime, default=datetime.utcnow)

    competition  = relationship("Competition", back_populates="seasons")
    team_seasons = relationship("TeamSeason", back_populates="season")
    matches      = relationship("Match", back_populates="season")
    standings    = relationship("Standing", back_populates="season")

    __table_args__ = (
        UniqueConstraint("competition_id", "name", name="uq_season_competition_name"),
    )

    def __repr__(self):
        return f"<Season {self.name} – {self.competition_id}>"


# ─────────────────────────────────────────
# TEAM
# ─────────────────────────────────────────

class Club(Base):
    __tablename__ = "clubs"
    id = Column(Integer, primary_key=True)
    country_id = Column(Integer, ForeignKey("countries.id"), nullable=False)
    catalog_key = Column(String(30), unique=True)
    name = Column(String(150), nullable=False)
    city = Column(String(100))
    founded = Column(Integer)
    is_active = Column(Boolean, nullable=False, default=True)
    predecessor_club_id = Column(Integer, ForeignKey("clubs.id"), nullable=True)
    last_division = Column(Integer, nullable=True)
    status_note = Column(String(250), nullable=True)
    predecessor = relationship("Club", remote_side=[id], foreign_keys=[predecessor_club_id])
    teams = relationship("Team", back_populates="club")


class Team(Base):
    __tablename__ = "teams"

    id         = Column(Integer, primary_key=True)
    country_id = Column(Integer, ForeignKey("countries.id"), nullable=False)
    name       = Column(String(150), nullable=False)
    short_name = Column(String(50))
    city       = Column(String(100))
    stadium    = Column(String(150))
    founded    = Column(Integer)          # año de fundación
    club_id = Column(Integer, ForeignKey("clubs.id"), nullable=True)
    parent_team_id = Column(Integer, ForeignKey("teams.id"), nullable=True)
    catalog_key = Column(String(30), nullable=True, unique=True)
    territory = Column(String(100), nullable=True)
    size = Column(String(1), nullable=True)
    club = relationship("Club", back_populates="teams")
    parent_team = relationship("Team", remote_side="Team.id", foreign_keys=[parent_team_id])
    # Ratings para simulación (0-100)
    attack     = Column(Float, default=50.0)
    defense    = Column(Float, default=50.0)
    morale     = Column(Float, default=50.0)  # factor dinámico
    gender     = Column(String(1), nullable=False, default="M")  # "M"/"F"
    is_active  = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    country      = relationship("Country", back_populates="teams")
    players      = relationship("Player", back_populates="team")
    team_seasons = relationship("TeamSeason", back_populates="team")
    home_matches = relationship("Match", foreign_keys="Match.home_team_id", back_populates="home_team")
    away_matches = relationship("Match", foreign_keys="Match.away_team_id", back_populates="away_team")

    def __repr__(self):
        return f"<Team {self.name}>"


# ─────────────────────────────────────────
# TEAM SEASON (relación equipo ↔ temporada)
# ─────────────────────────────────────────

class TeamSeason(Base):
    """
    Registra qué equipos participan en cada temporada.
    Permite ascensos/descensos entre temporadas sin modificar el equipo.
    """
    __tablename__ = "team_seasons"

    id        = Column(Integer, primary_key=True)
    team_id   = Column(Integer, ForeignKey("teams.id"), nullable=False)
    season_id = Column(Integer, ForeignKey("seasons.id"), nullable=False)
    group_number = Column(Integer, nullable=True)
    side = Column(String(1), nullable=True)  # Sinnoh: historical W/E
    is_promoted   = Column(Boolean, default=False)   # ascendió al final
    is_relegated  = Column(Boolean, default=False)   # descendió al final

    team   = relationship("Team", back_populates="team_seasons")
    season = relationship("Season", back_populates="team_seasons")

    __table_args__ = (
        UniqueConstraint("team_id", "season_id", name="uq_team_season"),
    )


# ─────────────────────────────────────────
# PLAYER
# ─────────────────────────────────────────

class Player(Base):
    __tablename__ = "players"

    id         = Column(Integer, primary_key=True)
    team_id    = Column(Integer, ForeignKey("teams.id"), nullable=True)  # nullable = sin equipo
    first_name = Column(String(100), nullable=False)
    last_name  = Column(String(100), nullable=False)
    position   = Column(String(30))   # GK, DEF, MID, FWD
    dorsal     = Column(Integer, nullable=True)   # número de camiseta
    is_titular = Column(Boolean, default=True)    # True=plantilla principal, False=filial
    nationality = Column(String(100))
    birth_date = Column(DateTime)
    # Atributos de habilidad (0-100)
    overall    = Column(Float, default=50.0)
    pace       = Column(Float, default=50.0)
    shooting   = Column(Float, default=50.0)
    passing    = Column(Float, default=50.0)
    defending  = Column(Float, default=50.0)
    stamina    = Column(Float, default=50.0)   # resistencia: afecta rendimiento al entrar
    is_active  = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    team         = relationship("Team", back_populates="players")
    match_events = relationship("MatchEvent", back_populates="player", foreign_keys="[MatchEvent.player_id]")

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def __repr__(self):
        return f"<Player {self.full_name}>"


# ─────────────────────────────────────────
# MATCH
# ─────────────────────────────────────────

class Match(Base):
    __tablename__ = "matches"

    id           = Column(Integer, primary_key=True)
    season_id    = Column(Integer, ForeignKey("seasons.id"), nullable=False)
    home_team_id = Column(Integer, ForeignKey("teams.id"), nullable=False)
    away_team_id = Column(Integer, ForeignKey("teams.id"), nullable=False)
    matchday     = Column(Integer)            # jornada (ligas) o None (copas)
    round        = Column(Enum(MatchRound), default=MatchRound.REGULAR)
    status       = Column(Enum(MatchStatus), default=MatchStatus.SCHEDULED)
    scheduled_at = Column(DateTime)
    played_at    = Column(DateTime)
    home_score   = Column(Integer)
    away_score   = Column(Integer)
    # Para copas: ida/vuelta
    is_second_leg     = Column(Boolean, default=False)
    first_leg_match_id = Column(Integer, ForeignKey("matches.id"), nullable=True)
    notes        = Column(Text)
    lineup_payload = deferred(Column(Text, nullable=True))  # historical match-day XI + bench
    created_at   = Column(DateTime, default=datetime.utcnow)

    season    = relationship("Season", back_populates="matches")
    home_team = relationship("Team", foreign_keys=[home_team_id], back_populates="home_matches")
    away_team = relationship("Team", foreign_keys=[away_team_id], back_populates="away_matches")
    events    = relationship("MatchEvent", back_populates="match")
    first_leg = relationship("Match", remote_side="Match.id", foreign_keys=[first_leg_match_id])

    __table_args__ = (
        CheckConstraint("home_team_id != away_team_id", name="ck_different_teams"),
    )

    def __repr__(self):
        return f"<Match {self.home_team_id} vs {self.away_team_id} | {self.status}>"


# ─────────────────────────────────────────
# MATCH EVENT
# ─────────────────────────────────────────

class MatchEvent(Base):
    __tablename__ = "match_events"

    id           = Column(Integer, primary_key=True)
    match_id     = Column(Integer, ForeignKey("matches.id"), nullable=False)
    player_id    = Column(Integer, ForeignKey("players.id"), nullable=True)   # entra / protagonista
    player_out_id = Column(Integer, ForeignKey("players.id"), nullable=True)  # sale (sustituciones)
    team_id      = Column(Integer, ForeignKey("teams.id"), nullable=False)
    type         = Column(Enum(EventType), nullable=False)
    minute       = Column(Integer)
    extra_time   = Column(Boolean, default=False)
    notes        = Column(String(255))

    match      = relationship("Match", back_populates="events")
    player     = relationship("Player", back_populates="match_events",
                              foreign_keys="[MatchEvent.player_id]")
    player_out = relationship("Player", foreign_keys="[MatchEvent.player_out_id]")

    def __repr__(self):
        return f"<Event {self.type} min.{self.minute}>"


# ─────────────────────────────────────────
# STANDING (tabla de posiciones)
# ─────────────────────────────────────────

class Standing(Base):
    """
    Snapshot de la tabla de posiciones. Se recalcula tras cada jornada.
    """
    __tablename__ = "standings"

    id        = Column(Integer, primary_key=True)
    season_id = Column(Integer, ForeignKey("seasons.id"), nullable=False)
    team_id   = Column(Integer, ForeignKey("teams.id"), nullable=False)
    position  = Column(Integer)
    played    = Column(Integer, default=0)
    won       = Column(Integer, default=0)
    drawn     = Column(Integer, default=0)
    lost      = Column(Integer, default=0)
    goals_for     = Column(Integer, default=0)
    goals_against = Column(Integer, default=0)
    goal_diff     = Column(Integer, default=0)
    points        = Column(Integer, default=0)
    form          = Column(String(10))   # ej: "WWDLW"
    updated_at    = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    season = relationship("Season", back_populates="standings")
    team   = relationship("Team")

    __table_args__ = (
        UniqueConstraint("season_id", "team_id", name="uq_standing_season_team"),
    )

    def __repr__(self):
        return f"<Standing {self.team_id} | {self.points}pts>"


# ─────────────────────────────────────────
# ENGINE FACTORY
# ─────────────────────────────────────────

def get_engine(db_url: str | None = None):
    """
    Para SQLite local:     get_engine()
    Para PostgreSQL:       get_engine("postgresql://user:pass@host/db")
    """
    db_url = db_url or os.environ.get("FOOTBALL_DB_URL", "sqlite:///football_league.db")
    connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
    return create_engine(db_url, connect_args=connect_args, echo=False)


def init_db(engine):
    Base.metadata.create_all(engine)
    # SQLite upgrades are additive; old Johto records remain intact.
    if engine.dialect.name == "sqlite":
        additions = {"matches": {"lineup_payload": "TEXT"}, "clubs": {"is_active":"BOOLEAN NOT NULL DEFAULT 1","predecessor_club_id":"INTEGER REFERENCES clubs(id)","last_division":"INTEGER","status_note":"VARCHAR(250)"}, "teams": {"club_id": "INTEGER REFERENCES clubs(id)", "parent_team_id": "INTEGER REFERENCES teams(id)",
                      "catalog_key": "VARCHAR(30)", "territory": "VARCHAR(100)", "size": "VARCHAR(1)"},
                     "team_seasons": {"group_number": "INTEGER", "side": "VARCHAR(1)"},
                     "season_accounts": {"owner_funding":"INTEGER NOT NULL DEFAULT 0","debt_interest":"INTEGER NOT NULL DEFAULT 0",**{k:"INTEGER NOT NULL DEFAULT 0" for k in ("commercial_income","international_income","facility_cost","capital_expenditure","travel_cost","bank_draw","bank_principal","bank_interest","dividends","operating_shock")}}}
        with engine.begin() as conn:
            for table, fields in additions.items():
                present = {c["name"] for c in inspect(conn).get_columns(table)}
                for name, ddl in fields.items():
                    if name not in present:
                        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_teams_catalog_key ON teams(catalog_key)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_player_movements_player_id ON player_movements(player_id)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_player_movements_year ON player_movements(year)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_season_accounts_year ON season_accounts(year)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_commercial_seasons_year ON commercial_seasons(year)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_matches_season_status ON matches(season_id,status)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_player_contracts_team_status ON player_contracts(team_id,status)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_players_active_team ON players(is_active,team_id)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_institution_reviews_year ON institution_reviews(year)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_financial_controls_year ON financial_controls(year)"))


def get_session(engine):
    Session = sessionmaker(bind=engine)
    return Session()

class FifpEdition(Base):
    """Edición inmutable de torneos internacionales; snapshots de clubes y jugadores."""
    __tablename__="fifp_editions"
    id=Column(Integer,primary_key=True)
    kind=Column(String(20),nullable=False)
    gender=Column(String(1),nullable=False)
    year=Column(Integer,nullable=False)
    payload=Column(Text,nullable=False)
    created_at=Column(DateTime,default=datetime.utcnow)
    __table_args__=(UniqueConstraint("kind","gender","year",name="uq_fifp_edition"),)

class JohtoReform(Base):
    """Un único calendario de reforma por base de datos."""
    __tablename__="johto_reform"
    id=Column(Integer,primary_key=True)
    start_year=Column(Integer,nullable=False)

# ── Gestión económica y deportiva (aditiva; no cambia tablas existentes) ──
class TeamFinance(Base):
    __tablename__="team_finances"
    team_id=Column(Integer,ForeignKey("teams.id"),primary_key=True)
    balance=Column(Integer,nullable=False)
    team=relationship("Team")

class SeasonAccount(Base):
    __tablename__="season_accounts"
    id=Column(Integer,primary_key=True)
    team_id=Column(Integer,ForeignKey("teams.id"),nullable=False)
    year=Column(Integer,nullable=False)
    division=Column(Integer,nullable=False)
    opening=Column(Integer,nullable=False)
    gate=Column(Integer,nullable=False,default=0)
    tv=Column(Integer,nullable=False,default=0)
    sponsors=Column(Integer,nullable=False,default=0)
    prizes=Column(Integer,nullable=False,default=0)
    wages=Column(Integer,nullable=False,default=0)
    operations=Column(Integer,nullable=False,default=0)
    operating_shock=Column(Integer,nullable=False,default=0)  # already included in operations
    dividends=Column(Integer,nullable=False,default=0)
    academy_cost=Column(Integer,nullable=False,default=0)
    transfers_in=Column(Integer,nullable=False,default=0)
    transfers_out=Column(Integer,nullable=False,default=0)
    closing=Column(Integer,nullable=False)
    owner_funding=Column(Integer,nullable=False,default=0)
    debt_interest=Column(Integer,nullable=False,default=0)
    commercial_income=Column(Integer,nullable=False,default=0)
    international_income=Column(Integer,nullable=False,default=0)
    facility_cost=Column(Integer,nullable=False,default=0)
    capital_expenditure=Column(Integer,nullable=False,default=0)
    travel_cost=Column(Integer,nullable=False,default=0)
    bank_draw=Column(Integer,nullable=False,default=0)
    bank_principal=Column(Integer,nullable=False,default=0)
    bank_interest=Column(Integer,nullable=False,default=0)
    __table_args__=(UniqueConstraint("team_id","year"),)

class SeasonBudget(Base):
    """Next-course plan set after domestic settlement, separate from cash."""
    __tablename__="season_budgets"
    id=Column(Integer,primary_key=True)
    team_id=Column(Integer,ForeignKey("teams.id"),nullable=False)
    year=Column(Integer,nullable=False)
    expected_revenue=Column(Integer,nullable=False)
    payroll_limit=Column(Integer,nullable=False)
    transfer_limit=Column(Integer,nullable=False)
    cash_reserve=Column(Integer,nullable=False)
    __table_args__=(UniqueConstraint("team_id","year"),)

class MarketCycle(Base):
    __tablename__="market_cycles"
    id=Column(Integer,primary_key=True)
    region=Column(String(3),nullable=False)
    gender=Column(String(1),nullable=False)
    year=Column(Integer,nullable=False)
    __table_args__=(UniqueConstraint("region","gender","year"),)

class PlayerMovement(Base):
    __tablename__="player_movements"
    id=Column(Integer,primary_key=True)
    player_id=Column(Integer,ForeignKey("players.id"),nullable=False)
    name=Column(String(201),nullable=False)
    year=Column(Integer,nullable=False)
    kind=Column(String(30),nullable=False)
    from_team_id=Column(Integer,ForeignKey("teams.id"),nullable=True)
    to_team_id=Column(Integer,ForeignKey("teams.id"),nullable=True)
    fee=Column(Integer,nullable=False,default=0)

class AcademyProspect(Base):
    __tablename__="academy_prospects"
    id=Column(Integer,primary_key=True)
    team_id=Column(Integer,ForeignKey("teams.id"),nullable=False,index=True)
    name=Column(String(201),nullable=False)
    first_name=Column(String(100),nullable=False)
    last_name=Column(String(100),nullable=False)
    birth_year=Column(Integer,nullable=False)
    position=Column(String(30),nullable=False)
    overall=Column(Float,nullable=False)
    potential=Column(Float,nullable=False)
    intake_year=Column(Integer,nullable=False)
    player_id=Column(Integer,ForeignKey("players.id"))
    status=Column(String(20),nullable=False,default="academy")

class PlayerContract(Base):
    """Terms are simulator seasons: [start_year, end_year), salary per season."""
    __tablename__="player_contracts"
    id=Column(Integer,primary_key=True)
    player_id=Column(Integer,ForeignKey("players.id"),nullable=False,index=True)
    team_id=Column(Integer,ForeignKey("teams.id"),nullable=False,index=True)
    start_year=Column(Integer,nullable=False)
    end_year=Column(Integer,nullable=False)
    annual_wage=Column(Integer,nullable=False)
    status=Column(String(24),nullable=False,default="active")
    ended_year=Column(Integer,nullable=True)
    __table_args__=(CheckConstraint("end_year > start_year"),CheckConstraint("annual_wage >= 0"),)

class FreeAgent(Base):
    __tablename__="free_agents"
    player_id=Column(Integer,ForeignKey("players.id"),primary_key=True)
    region=Column(String(3),nullable=False,index=True)
    gender=Column(String(1),nullable=False,index=True)
    available_year=Column(Integer,nullable=False)
    last_team_id=Column(Integer,ForeignKey("teams.id"),nullable=True)
    status=Column(String(20),nullable=False,default="available")
    player=relationship("Player")

class InternationalMarketCycle(Base):
    __tablename__="international_market_cycles"
    id=Column(Integer,primary_key=True)
    gender=Column(String(1),nullable=False)
    year=Column(Integer,nullable=False)
    transfers=Column(Integer,nullable=False,default=0)
    free_signings=Column(Integer,nullable=False,default=0)
    regions=Column(String(100),nullable=False)
    __table_args__=(UniqueConstraint("gender","year"),)

# A player cannot have two active agreements; ended agreements remain historical.
Index("uq_player_contract_active",PlayerContract.player_id,unique=True,sqlite_where=PlayerContract.status=="active",postgresql_where=PlayerContract.status=="active")

class PlayerLoan(Base):
    __tablename__="player_loans"
    id=Column(Integer,primary_key=True)
    player_id=Column(Integer,ForeignKey("players.id"),nullable=False,index=True)
    lender_id=Column(Integer,ForeignKey("teams.id"),nullable=False,index=True)
    borrower_id=Column(Integer,ForeignKey("teams.id"),nullable=False,index=True)
    start_year=Column(Integer,nullable=False)
    end_year=Column(Integer,nullable=False)
    annual_wage=Column(Integer,nullable=False)
    borrower_wage=Column(Integer,nullable=False)
    lender_delta=Column(Float,nullable=False,default=0)
    borrower_delta=Column(Float,nullable=False,default=0)
    original_number=Column(Integer)
    original_starter=Column(Boolean,nullable=False)
    status=Column(String(20),nullable=False,default="active")
    __table_args__=(CheckConstraint("lender_id != borrower_id"),CheckConstraint("end_year > start_year"),
                    CheckConstraint("borrower_wage >= 0 AND borrower_wage <= annual_wage"),)
Index("uq_player_loan_active",PlayerLoan.player_id,unique=True,sqlite_where=PlayerLoan.status=="active",postgresql_where=PlayerLoan.status=="active")

class InstitutionFinance(Base):
    __tablename__="institution_finances"
    club_id=Column(Integer,ForeignKey("clubs.id"),primary_key=True)
    owner_type=Column(String(30),nullable=False)
    owner_name=Column(String(150),nullable=False)
    owner_reserve=Column(Integer,nullable=False)
    status=Column(String(30),nullable=False,default="solvent")
    deficit_years=Column(Integer,nullable=False,default=0)

class InstitutionReview(Base):
    __tablename__="institution_reviews"
    id=Column(Integer,primary_key=True)
    club_id=Column(Integer,ForeignKey("clubs.id"),nullable=False,index=True)
    year=Column(Integer,nullable=False)
    balance=Column(Integer,nullable=False)
    debt=Column(Integer,nullable=False)
    owner_funding=Column(Integer,nullable=False,default=0)
    interest=Column(Integer,nullable=False,default=0)
    status=Column(String(30),nullable=False)
    successor_club_id=Column(Integer,ForeignKey("clubs.id"))
    __table_args__=(UniqueConstraint("club_id","year"),)

# Commercial and infrastructure system. Each section has a simulated allocation
# of seating and facilities; this is not a registry of physical shared stadiums.
class CommercialProfile(Base):
    __tablename__="commercial_profiles"
    team_id=Column(Integer,ForeignKey("teams.id"),primary_key=True)
    reputation=Column(Float,nullable=False)
    supporters=Column(Integer,nullable=False)
    capacity=Column(Integer,nullable=False)
    condition=Column(Integer,nullable=False)
    training_level=Column(Integer,nullable=False)
    academy_level=Column(Integer,nullable=False)
    first_year=Column(Integer,nullable=False)

class Sponsorship(Base):
    __tablename__="sponsorships"
    id=Column(Integer,primary_key=True)
    team_id=Column(Integer,ForeignKey("teams.id"),nullable=False,index=True)
    name=Column(String(150),nullable=False)
    start_year=Column(Integer,nullable=False)
    end_year=Column(Integer,nullable=False)
    annual_fee=Column(Integer,nullable=False)
    bonus=Column(Integer,nullable=False)
    __table_args__=(UniqueConstraint("team_id","start_year"),CheckConstraint("end_year > start_year"),CheckConstraint("annual_fee >= 0 AND bonus >= 0"))

class MatchReceipt(Base):
    __tablename__="match_receipts"
    match_id=Column(Integer,ForeignKey("matches.id"),primary_key=True)
    capacity=Column(Integer,nullable=False)
    attendance=Column(Integer,nullable=False)
    ticket_price=Column(Integer,nullable=False)
    gross=Column(Integer,nullable=False)
    home_share=Column(Integer,nullable=False)
    away_share=Column(Integer,nullable=False)
    neutral=Column(Boolean,nullable=False)

class CommercialSeason(Base):
    __tablename__="commercial_seasons"
    id=Column(Integer,primary_key=True)
    team_id=Column(Integer,ForeignKey("teams.id"),nullable=False,index=True)
    year=Column(Integer,nullable=False)
    capacity=Column(Integer,nullable=False)
    supporters=Column(Integer,nullable=False)
    reputation=Column(Float,nullable=False)
    home_matches=Column(Integer,nullable=False)
    attendance=Column(Integer,nullable=False)
    ticket_price=Column(Integer,nullable=False)
    sponsor_bonus=Column(Integer,nullable=False)
    sponsor_id=Column(Integer,ForeignKey("sponsorships.id"),nullable=False)
    investment=Column(String(40),nullable=True)
    investment_cost=Column(Integer,nullable=False,default=0)
    next_capacity=Column(Integer,nullable=False)
    next_reputation=Column(Float,nullable=False)
    next_supporters=Column(Integer,nullable=False)
    next_condition=Column(Integer,nullable=False)
    next_training=Column(Integer,nullable=False)
    next_academy=Column(Integer,nullable=False)
    __table_args__=(UniqueConstraint("team_id","year"),)

class FifpClubSettlement(Base):
    __tablename__="fifp_club_settlements"
    id=Column(Integer,primary_key=True)
    edition_id=Column(Integer,ForeignKey("fifp_editions.id"),nullable=False)
    team_id=Column(Integer,ForeignKey("teams.id"),nullable=False,index=True)
    account_year=Column(Integer,nullable=False)
    amount=Column(Integer,nullable=False)
    __table_args__=(UniqueConstraint("edition_id","team_id"),)

# Bank financing is separate from negative cash (overdraft). Annual payments
# are audited independently of the sporting results and ownership.
class BankLoan(Base):
    __tablename__="bank_loans"
    id=Column(Integer,primary_key=True)
    team_id=Column(Integer,ForeignKey("teams.id"),nullable=False,index=True)
    start_year=Column(Integer,nullable=False)
    maturity_year=Column(Integer,nullable=False)
    principal=Column(Integer,nullable=False)
    outstanding=Column(Integer,nullable=False)
    rate_bps=Column(Integer,nullable=False)
    interest_arrears=Column(Integer,nullable=False,default=0)
    principal_arrears=Column(Integer,nullable=False,default=0)
    status=Column(String(20),nullable=False,default="active")
    __table_args__=(UniqueConstraint("team_id","start_year"),CheckConstraint("principal > 0 AND outstanding >= 0 AND outstanding <= principal"),
                    CheckConstraint("maturity_year > start_year AND rate_bps >= 0 AND interest_arrears >= 0 AND principal_arrears >= 0"))
Index("uq_bank_loan_active",BankLoan.team_id,unique=True,sqlite_where=BankLoan.status=="active",postgresql_where=BankLoan.status=="active")

class BankPayment(Base):
    __tablename__="bank_payments"
    id=Column(Integer,primary_key=True)
    loan_id=Column(Integer,ForeignKey("bank_loans.id"),nullable=False,index=True)
    year=Column(Integer,nullable=False)
    principal_due=Column(Integer,nullable=False)
    interest_due=Column(Integer,nullable=False)
    principal_paid=Column(Integer,nullable=False)
    interest_paid=Column(Integer,nullable=False)
    outstanding=Column(Integer,nullable=False)
    arrears=Column(Integer,nullable=False)
    __table_args__=(UniqueConstraint("loan_id","year"),)

class OwnershipChange(Base):
    __tablename__="ownership_changes"
    id=Column(Integer,primary_key=True)
    club_id=Column(Integer,ForeignKey("clubs.id"),nullable=False,index=True)
    year=Column(Integer,nullable=False)
    previous_owner=Column(String(150),nullable=False)
    previous_type=Column(String(30),nullable=False)
    new_owner=Column(String(150),nullable=False)
    new_type=Column(String(30),nullable=False)
    new_reserve=Column(Integer,nullable=False)
    funding=Column(Integer,nullable=False)
    reason=Column(String(150),nullable=False)
    __table_args__=(UniqueConstraint("club_id","year"),)

class FinancialControl(Base):
    __tablename__="financial_controls"
    id=Column(Integer,primary_key=True)
    club_id=Column(Integer,ForeignKey("clubs.id"),nullable=False,index=True)
    year=Column(Integer,nullable=False)
    revenue=Column(Integer,nullable=False)
    operating_result=Column(Integer,nullable=False)
    wages=Column(Integer,nullable=False)
    wage_ratio=Column(Float,nullable=False)
    cash=Column(Integer,nullable=False)
    bank_debt=Column(Integer,nullable=False)
    arrears=Column(Integer,nullable=False)
    status=Column(String(20),nullable=False)
    reason=Column(String(250),nullable=False)
    __table_args__=(UniqueConstraint("club_id","year"),)
