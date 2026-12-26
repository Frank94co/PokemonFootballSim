"""Contracts, salary commitments, releases and free-agent records."""
from collections import defaultdict
from datetime import datetime
import random
from sqlalchemy.orm import joinedload
from sqlalchemy import func
from models import Country
from models import PlayerContract,FreeAgent,PlayerMovement,Player,Team

def record(s,p,year,kind,origin=None,destination=None,fee=0):
    s.flush([p])
    s.add(PlayerMovement(player_id=p.id,name=p.full_name,year=year,kind=kind,
                         from_team_id=origin,to_team_id=destination,fee=fee))

def get_age(p,year):
    return year-p.birth_date.year if p.birth_date else 25

class ContractBook:
    def __init__(self,s,team_ids):
        self.s=s
        self.current={c.player_id:c for c in s.query(PlayerContract).filter(
            PlayerContract.team_id.in_(team_ids),PlayerContract.status=="active").order_by(PlayerContract.id)}
    def sign(self,p,t,year,salary,*,duration=None):
        rng=random.Random(f"contract:{p.id}:{t.id}:{year}")
        age=get_age(p,year)
        duration=duration or min(rng.randint(2,4),max(1,35-age))
        c=PlayerContract(player_id=p.id,team_id=t.id,start_year=year,end_year=year+duration,
                         annual_wage=int(salary),status="active")
        self.s.add(c);self.current[p.id]=c;return c
    def end(self,p,year,reason):
        c=self.current.pop(p.id,None)
        if c:
            c.status=reason;c.ended_year=year
        return c
    def ensure(self,p,t,year,salary):
        c=self.current.get(p.id)
        if c and c.team_id==t.id and c.start_year<=year<c.end_year:return c
        if c:self.end(p,year,"expired" if c.end_year<=year else "terminated")
        return self.sign(p,t,year,salary)
    def severance(self,p,year):
        c=self.current.get(p.id)
        return int(c.annual_wage*.25*max(0,c.end_year-year)) if c else 0
    def release(self,p,t,year,kind):
        """Returns early-termination cost; retains the player's PK."""
        old=self.current.get(p.id)
        c=self.end(p,year,"retired" if kind=="retired" else "expired" if old and old.end_year<=year else "terminated")
        # Retirement and natural expiry entail no severance.
        cost=0 if kind=="retired" or not c or c.end_year<=year else int(c.annual_wage*.25*(c.end_year-year))
        p.is_active=False;p.team=None
        if kind!="retired":
            region=t.country.code
            agent=self.s.get(FreeAgent,p.id)
            if agent is None:
                agent=FreeAgent(player_id=p.id,region=region,gender=t.gender,available_year=year,last_team_id=t.id,status="available");self.s.add(agent)
            else:
                agent.region=region;agent.gender=t.gender;agent.available_year=year
                agent.last_team_id=t.id;agent.status="available"
        else:
            agent=self.s.get(FreeAgent,p.id)
            if agent:agent.status="retired"
        record(self.s,p,year,kind,t.id,fee=cost)
        return cost
    def hire(self,agent,p,t,year,salary,number,starter=False):
        if p.team_id is not None or agent.status!="available":raise ValueError("El agente ya no está libre")
        p.team=t;p.is_active=True;p.dorsal=number;p.is_titular=starter
        agent.status="signed";self.sign(p,t,year,salary)
        record(self.s,p,year,"free_transfer",agent.last_team_id,t.id,0)

def available_agents(s,gender,year,region=None):
    q=s.query(FreeAgent).options(joinedload(FreeAgent.player)).join(Player).filter(
        FreeAgent.status=="available",FreeAgent.gender==gender,FreeAgent.available_year<=year,Player.team_id.is_(None),Player.is_active.is_(False))
    if region:q=q.filter(FreeAgent.region==region)
    return [a for a in q.order_by(Player.overall.desc(),Player.id) if get_age(a.player,year)<35]

def retire_old_agents(s,gender,year,region=None):
    q=s.query(FreeAgent).options(joinedload(FreeAgent.player)).join(Player).filter(
        FreeAgent.status=="available",FreeAgent.gender==gender,FreeAgent.available_year<=year,Player.team_id.is_(None))
    if region:q=q.filter(FreeAgent.region==region)
    for a in q:
        age=get_age(a.player,year)
        unemployed=max(0,year-a.available_year)
        rng=random.Random(f"free-agent-exit:{a.player_id}:{year}")
        # A contractless career is not an infinite waiting list. Allow talented
        # young players longer to find a club, but keep a bounded active pool.
        chance={2:.10,3:.35,4:.75,5:.95}.get(unemployed,0)
        if age<23:chance*=.45
        elif age>=30:chance=min(1,chance*1.45)
        if (a.player.overall or 0)>=75:chance*=.70
        if age>=35 or unemployed>=6 or rng.random()<chance:
            a.status="retired"
            record(s,a.player,year,"retired" if age>=35 else "free_agent_exit",a.last_team_id)


def recover_legacy_agents(s,region,gender,year):
    """Only old, explicitly recorded releases; never revive retired players or
    guess the status of an arbitrary inactive player."""
    latest=s.query(PlayerMovement.player_id,func.max(PlayerMovement.id).label("mid")).group_by(PlayerMovement.player_id).subquery()
    rows=s.query(PlayerMovement,Player,Team).join(latest,latest.c.mid==PlayerMovement.id).join(Player,Player.id==PlayerMovement.player_id).join(Team,Team.id==PlayerMovement.from_team_id).join(Country,Country.id==Team.country_id).outerjoin(FreeAgent,FreeAgent.player_id==Player.id).filter(
        PlayerMovement.kind=="released",PlayerMovement.year<=year,Country.code==region,Team.gender==gender,Player.is_active.is_(False),Player.team_id==Team.id,FreeAgent.player_id.is_(None)).all()
    for m,p,t in rows:
        p.team=None
        s.add(FreeAgent(player_id=p.id,region=region,gender=gender,available_year=m.year,last_team_id=t.id,status="retired" if get_age(p,year)>=35 else "available"))
    s.flush()
