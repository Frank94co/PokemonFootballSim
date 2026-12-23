"""A single international transfer window per branch/course, after domestic closings.
No match results or archived FIFP squads are rewritten.
"""
from collections import defaultdict
from datetime import datetime
import random
from sqlalchemy.orm import selectinload,joinedload
from models import (Country,Competition,CompetitionType,Season,Match,MatchStatus,Team,Player,
                    MarketCycle,InternationalMarketCycle,TeamFinance,SeasonAccount,SeasonBudget,AcademyProspect,PlayerMovement,PlayerLoan)
from club_management import membership,tier,wage,value,age
from player_names import REGION_NAMES,generate_name
from dynamic_budget import salary_quote,can_recruit,available_transfer
from player_contracts import ContractBook,available_agents,record

def window_status(s,year,gender):
    existing=s.query(InternationalMarketCycle).filter_by(year=year,gender=gender).first()
    if existing:
        return {"state":"completed","year":year,"gender":gender,"regions":existing.regions.split(","),"transfers":existing.transfers,"free_signings":existing.free_signings}
    initialized={code for code, in s.query(Country.code).join(Competition).filter(
        Competition.gender==gender,Competition.type==CompetitionType.LEAGUE).distinct()}
    initialized&=set(REGION_NAMES)
    closed={r for r, in s.query(MarketCycle.region).filter_by(year=year,gender=gender)}
    waiting=sorted(initialized-closed)
    if len(initialized)<2:return {"state":"waiting","reason":"Se necesitan al menos dos federaciones inicializadas.","regions":sorted(initialized)}
    if waiting:return {"state":"waiting","reason":"Falta cerrar el curso en: "+", ".join(REGION_NAMES[r] for r in waiting),"regions":sorted(initialized)}
    # Closing ledger must be latest; no new match can already have begun.
    started=s.query(Match.id).join(Season).join(Competition).join(Country).filter(
        Country.code.in_(initialized),Competition.gender==gender,Season.name==str(year+1),
        Match.status.in_([MatchStatus.IN_PROGRESS,MatchStatus.FINISHED])).first()
    later=s.query(MarketCycle.id).filter(MarketCycle.region.in_(initialized),MarketCycle.gender==gender,MarketCycle.year>year).first()
    if started or later:return {"state":"unavailable","reason":"El curso siguiente ya comenzó o fue cerrado; no se altera el pasado.","regions":sorted(initialized)}
    if not all(membership(s,r,gender,year+1) for r in initialized):
        return {"state":"waiting","reason":"Faltan inscripciones del curso siguiente.","regions":sorted(initialized)}
    return {"state":"ready","regions":sorted(initialized),"year":year,"gender":gender}

def run_window(s,year,gender):
    status=window_status(s,year,gender)
    if status["state"]!="ready":return status
    regions=status["regions"];nxt=year+1
    divs={tid:(r,d) for r in regions for tid,d in membership(s,r,gender,nxt).items()}
    # Limit international professional recruitment to tiers 1–3; lower tiers
    # may be sellers, but the market cannot force a sale from a reserve side.
    finances={f.team_id:f for f in s.query(TeamFinance).filter(TeamFinance.team_id.in_(divs))}
    accounts={a.team_id:a for a in s.query(SeasonAccount).filter(SeasonAccount.team_id.in_(divs),SeasonAccount.year==year)}
    teams={t.id:t for t in s.query(Team).options(selectinload(Team.players),joinedload(Team.country)).filter(
        Team.id.in_(divs),Team.is_active.is_(True),Team.parent_team_id.is_(None))
        if t.id in finances and t.id in accounts}
    plans={p.team_id:p for p in s.query(SeasonBudget).filter(SeasonBudget.team_id.in_(teams),SeasonBudget.year==nxt)}
    blocked={i for loan in s.query(PlayerLoan).filter_by(status="active") for i in (loan.lender_id,loan.borrower_id)}
    teams={i:t for i,t in teams.items() if i not in blocked}
    rosters={i:[p for p in t.players if p.is_active] for i,t in teams.items()}
    book=ContractBook(s,teams)
    offers=defaultdict(list)
    recruited={pid for pid, in s.query(PlayerMovement.player_id).filter(PlayerMovement.year==nxt,PlayerMovement.kind.in_(["transfer","free_transfer","international_transfer"]))}
    free=defaultdict(list)
    for a in available_agents(s,gender,nxt):
        if a.region in regions:free[a.player.position,a.region].append(a)
    for tid,t in teams.items():
        r,d=divs[tid]
        for p in rosters[tid]:
            # No purchase from a club implicitly displacing all its starters.
            if p.id not in recruited and not p.is_titular and (age(p,nxt) or 99)<=30:
                offers[r,p.position].append((tid,p))
    for arr in offers.values():arr.sort(key=lambda row:(-(row[1].overall or 0),row[0],row[1].id))
    rng=random.Random(f"interregional:{year}:{gender}")
    from institution_management import administration_teams
    administration=administration_teams(s)
    from financial_control import due_reserves
    debt_reserve=due_reserves(s,teams,nxt)
    moved=set();transfers=free_signings=0
    def quote(tid,p):
        r,d=divs[tid]
        return salary_quote(p,nxt,plans.get(tid),rosters[tid],book,wage(p,nxt,d,r,gender))
    def average(tid):return sum(p.overall or 50 for p in rosters[tid])/max(1,len(rosters[tid]))
    def adjust(tid,before):
        t=teams[tid];delta=max(-2,min(2,(average(tid)-before)*.45))
        t.attack=max(25,min(99,t.attack+delta));t.defense=max(25,min(99,t.defense+delta))
    def release(tid,p):
        t=teams[tid];num=p.dorsal;rosters[tid].remove(p)
        cost=book.release(p,t,nxt,"released")
        finances[tid].balance-=cost;accounts[tid].operations+=cost
        return num
    def replacement(tid,pos,num):
        t=teams[tid];r,d=divs[tid]
        a,b=generate_name(r,gender,rng=rng,used={(x.first_name,x.last_name) for x in rosters[tid]})
        level=round(max(28,min(79,average(tid)-rng.uniform(5,14))),1)
        p=Player(team=t,first_name=a,last_name=b,nationality=REGION_NAMES[r],birth_date=datetime(nxt-18,1,1),position=pos,dorsal=num,
                 is_titular=False,is_active=True,overall=level,pace=level,shooting=level,passing=level,defending=level,stamina=65)
        s.add(p);s.flush([p]);rosters[tid].append(p)
        s.add(AcademyProspect(team_id=tid,name=p.full_name,first_name=a,last_name=b,birth_year=nxt-18,position=pos,overall=level,
              potential=min(96,level+12),intake_year=nxt,player_id=p.id,status="graduated"))
        book.sign(p,t,nxt,quote(tid,p));record(s,p,nxt,"academy",None,tid)
    # Randomize order within each division without changing outcomes on retries.
    order=list(teams);rng.shuffle(order);order.sort(key=lambda i:divs[i][1])
    for tid in order:
        t=teams[tid];r,d=divs[tid];base=tier(r,gender,d)
        if tid in administration or tid in moved or d>3 or finances[tid].balance-debt_reserve.get(tid,0)<base*.25 or (r=="PAL" and t.name.startswith("Athletic Club Hozkailu")):continue
        foreign=sum(p.nationality!=REGION_NAMES[r] for p in rosters[tid])
        if foreign>=5:continue
        weak=min((p for p in rosters[tid] if not p.is_titular and p.id not in recruited),key=lambda p:p.overall or 0,default=None)
        if not weak:continue
        before=average(tid);minimum=(weak.overall or 0)+5
        # A free transfer has priority over a paid transfer, provided it improves the team.
        pool=[a for other in regions if other!=r for a in free[weak.position,other][:40] if a.status=="available" and (a.player.overall or 0)>=minimum and (age(a.player,nxt) or 99)<=32]
        limit=available_transfer(plans.get(tid),accounts[tid],finances[tid].balance,debt_reserve.get(tid,0),base)
        pool=[a for a in pool if can_recruit(a.player,weak,nxt,plans.get(tid),rosters[tid],book,wage(a.player,nxt,d,r,gender))]
        if pool and book.severance(weak,nxt)<=limit:
            a=max(pool,key=lambda a:a.player.overall or 0);p=a.player
            num=release(tid,weak)
            book.hire(a,p,t,nxt,quote(tid,p),num);rosters[tid].append(p)
            free_signings+=1;moved.add(tid);adjust(tid,before);continue
        candidates=sorted((item for other in regions if other!=r for item in offers[other,weak.position][:45]),key=lambda row:-(row[1].overall or 0))
        for seller,p in candidates:
            if seller in moved or p not in rosters[seller] or (p.overall or 0)<minimum or divs[seller][1]<d:continue
            if sum(x.position==p.position for x in rosters[seller])<2:continue
            fee=value(p,nxt);severance=book.severance(weak,nxt)
            if fee+severance>limit or not can_recruit(p,weak,nxt,plans.get(tid),rosters[tid],book,wage(p,nxt,d,r,gender)):continue
            old=average(seller);num=release(tid,weak);oldnum=p.dorsal
            rosters[seller].remove(p);p.team=t;p.dorsal=num;p.is_titular=False;rosters[tid].append(p)
            book.end(p,nxt,"transferred");book.sign(p,t,nxt,quote(tid,p))
            finances[tid].balance-=fee;finances[seller].balance+=fee
            accounts[tid].transfers_out+=fee;accounts[seller].transfers_in+=fee
            record(s,p,nxt,"international_transfer",seller,tid,fee)
            replacement(seller,p.position,oldnum);adjust(seller,old);adjust(tid,before)
            transfers+=1;moved.update((tid,seller));break
    for tid in moved:accounts[tid].closing=finances[tid].balance
    s.add(InternationalMarketCycle(year=year,gender=gender,regions=",".join(regions),transfers=transfers,free_signings=free_signings))
    s.flush()
    return {"state":"completed","year":year,"gender":gender,"regions":regions,"transfers":transfers,"free_signings":free_signings}
