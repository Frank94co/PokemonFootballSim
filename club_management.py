"""Contabilidad ficticia y mercado doméstico por sección; un proceso por curso.
Toda mutación ocurre dentro de la transacción de cierre, después de playoffs.
"""
from collections import defaultdict
from datetime import datetime
import random
from sqlalchemy import func
from sqlalchemy.orm import selectinload,joinedload
from models import (Country,Team,Player,Competition,CompetitionType,Season,Standing,TeamSeason,Match,MatchStatus,
                    TeamFinance,SeasonAccount,SeasonBudget,MarketCycle,PlayerMovement,AcademyProspect)
from player_names import generate_name,REGION_NAMES
from dynamic_budget import make_plan,salary_quote,can_recruit,available_transfer,transfer_price
from player_contracts import ContractBook, available_agents, retire_old_agents, recover_legacy_agents
REGION_FACTOR={"PAL":1.25,"GAL":1.25,"KAL":1.05,"TES":1.05,"JHT":.9,"KNT":.9,"SIN":.85,"HON":.8,"ALO":.45}
POSITIONS=("GK","DEF","MID","FWD")
def tier(region,gender,d):
    # Créditos ficticios anuales; decrecen con la categoría.
    return max(20000,int(2800000*REGION_FACTOR[region]*((1.0 if region=="TES" else .80 if region=="PAL" else .70) if gender=="F" else 1)*.47**(d-1)))
def operating_cost(base, division, profile, region, gender, year, team_id, recovery=False):
    # Additional administration, medical/scouting staff and occasional repairs.
    # Semi-professional tiers have a lighter fixed overhead.
    fixed = .24 + (.065 if division<=2 else .045 if division<=4 else -.025)
    if recovery:fixed*=.82
    staff = .003*(profile.training_level+profile.academy_level)
    rng=random.Random(f"operating-shock:{region}:{gender}:{year}:{team_id}")
    shock=int(base*rng.uniform(.045,.14)) if rng.random()<.025 else 0
    return int(base*(fixed+staff))+shock,shock

def age(p,year):return year-p.birth_date.year if p.birth_date else None
def value(p,year):
    a=age(p,year) or 25
    return max(1000,int(460*(max(15,p.overall or 50)/25)**5 * (1.2 if a<23 else 1 if a<30 else .5)))
def wage(p,year,d,region,gender):
    return max(120,int(tier(region,gender,d)*(.018 if d>=5 else .022)*(.5+(p.overall or 50)/100)))
def membership(s,region,gender,year):
    return dict(s.query(TeamSeason.team_id,Competition.division).join(Season,TeamSeason.season_id==Season.id)
          .join(Competition,Season.competition_id==Competition.id).join(Country,Country.id==Competition.country_id)
          .filter(Country.code==region,Competition.gender==gender,Competition.type==CompetitionType.LEAGUE,Season.name==str(year)).all())
def process_offseason(s,region,gender,year):
    s.flush();year=int(year);nxt=year+1
    if s.query(MarketCycle).filter_by(region=region,gender=gender,year=year).first():return False
    old=membership(s,region,gender,year);new=membership(s,region,gender,nxt)
    if not old or not new:return False
    # Never change a squad after the next course has begun.
    if s.query(Match.id).join(Season).join(Competition).join(Country).filter(
       Country.code==region,Competition.gender==gender,Season.name==str(nxt),Match.status.in_([MatchStatus.FINISHED,MatchStatus.IN_PROGRESS])).first():return False
    ids=set(old)|set(new)
    from player_loans import return_loans,issue_loans
    payroll_adjustments=return_loans(s,ids,year)
    teams={t.id:t for t in s.query(Team).options(selectinload(Team.players),joinedload(Team.country)).filter(Team.id.in_(ids))}
    finances={x.team_id:x for x in s.query(TeamFinance).filter(TeamFinance.team_id.in_(ids))}
    prospects=defaultdict(list)
    for p in s.query(AcademyProspect).filter(AcademyProspect.team_id.in_(ids),AcademyProspect.status=="academy"):
        prospects[p.team_id].append(p)
    from commercial_economy import prepare,annual
    from institution_management import administration_teams
    blocked=administration_teams(s)
    from financial_control import due_reserves
    debt_reserve=due_reserves(s,ids,year)
    profiles,sponsors,metrics,standings,international=prepare(s,region,gender,year,old,new,teams,tier)
    rng=random.Random(f"management:{region}:{gender}:{year}")
    ledgers={};rosters={};before={};plans={}
    book=ContractBook(s,ids)
    recover_legacy_agents(s,region,gender,nxt)
    retire_old_agents(s,gender,nxt,region)
    available=available_agents(s,gender,nxt,region)
    agents=defaultdict(list)
    for a in available:agents[a.player.position].append(a)
    def movement(p,kind,from_id=None,to_id=None,fee=0):
        s.flush([p])
        s.add(PlayerMovement(player_id=p.id,name=p.full_name,year=nxt,kind=kind,from_team_id=from_id,to_team_id=to_id,fee=fee))
    def avg(roster):return sum(p.overall or 50 for p in roster)/max(1,len(roster))
    def release(t,p,kind):
        rosters[t.id].remove(p)
        cost=book.release(p,t,nxt,kind)
        ledgers[t.id].operations+=cost;finances[t.id].balance-=cost
    def quote(t,p):
        return salary_quote(p,nxt,plans.get(t.id),rosters[t.id],book,wage(p,nxt,new[t.id],region,gender))
    def graduate(t,prospect,number=None):
        used={p.dorsal for p in rosters[t.id]}
        number=number if number is not None and number not in used else next(i for i in range(1,100) if i not in used)
        level=round(prospect.overall,1)
        p=Player(team=t,first_name=prospect.first_name,last_name=prospect.last_name,nationality=REGION_NAMES[region],
                 birth_date=datetime(prospect.birth_year,1,1),position=prospect.position,dorsal=number,is_titular=number<=11,
                 overall=level,pace=level,shooting=level,passing=level,defending=level,stamina=65,is_active=True)
        s.add(p);s.flush([p]);rosters[t.id].append(p)
        prospect.status="graduated";prospect.player_id=p.id
        book.sign(p,t,nxt,quote(t,p))
        movement(p,"academy",None,t.id)
        return p
    def intake(t,birth_year,pos):
        used={(p.first_name,p.last_name) for p in rosters[t.id]}|{(p.first_name,p.last_name) for p in prospects[t.id]}
        a,b=generate_name(region,gender,rng=rng,used=used)
        # Anchor development to the tier, rather than feeding a rising squad
        # average back into every new generation.
        rated=74 if gender=="F" else 80
        rated=max(27,rated-8*(new[t.id]-1))
        base=max(23,min(79,rated*.65+avg(rosters[t.id])*.35-rng.uniform(9,21)))
        potential=min(96,base+rng.uniform(6,21)+(3 if t.city=="Malva" else 0)+profiles[t.id].academy_level*.35)
        p=AcademyProspect(team_id=t.id,name=a+" "+b,first_name=a,last_name=b,birth_year=birth_year,
                          position=pos,overall=round(base,1),potential=round(potential,1),intake_year=nxt,status="academy")
        s.add(p);prospects[t.id].append(p);return p
    def fill_vacancy(t,pos,num):
        # Free recruits compete with the academy for genuine vacancies, not
        # only for one expiring reserve. Embargoes still prohibit signings.
        plan=plans[t.id]
        if t.id not in blocked and finances[t.id].balance>=0 and not (region=="PAL" and t.name.startswith("Athletic Club Hozkailu")):
            from dynamic_budget import commitments
            remaining=max(0,plan.payroll_limit-commitments(rosters[t.id],book,nxt))
            for a in agents[pos]:
                p=a.player
                if a.status!="available" or p.team_id is not None or a.last_team_id==t.id:continue
                if not max(25,avg(rosters[t.id])-12)<=(p.overall or 0)<=avg(rosters[t.id])+12:continue
                salary=quote(t,p)
                if salary>remaining:continue
                book.hire(a,p,t,nxt,salary,num,num<=11)
                rosters[t.id].append(p)
                return p
        return graduate(t,intake(t,nxt-18,pos),num)
    for tid in sorted(ids):
        t=teams[tid];d=old.get(tid,new.get(tid));base=tier(region,gender,d)
        roster=rosters[tid]=[p for p in t.players if p.is_active]
        for p in roster:
            if not p.birth_date:p.birth_date=datetime(year-rng.randint(18,33),rng.randint(1,12),rng.randint(1,28))
        before[tid]=avg(roster)
        for p in roster:
            book.ensure(p,t,year if tid in old else nxt,wage(p,year,d,region,gender))
        f=finances.get(tid)
        if f is None:
            f=TeamFinance(team_id=tid,balance=base);s.add(f);finances[tid]=f
        # No fictitious income for a new replacement club that did not play the season.
        exists=tid in old
        wages=(sum(book.current[p.id].annual_wage for p in roster)+payroll_adjustments[tid]) if exists else 0
        profile=profiles[tid]
        recovery=tid in blocked or f.balance<0
        ops,shock=operating_cost(base,d,profile,region,gender,year,tid,recovery) if exists else (0,0)
        youth=int(base*((.07 if t.city=="Malva" else .04)+.006*profile.academy_level)*(.72 if recovery else 1)) if tid in new and roster and exists else 0
        commercial=annual(s,t,profiles[tid],sponsors.get(tid),metrics[tid],standings.get(tid),international[tid],
                          region,gender,year,d,new.get(tid),base,f.balance-debt_reserve.get(tid,0),wages,youth,ops,tier,recovery) if exists else {
            k:0 for k in ("gate","tv","sponsors","prizes","commercial_income","international_income","facility_cost","travel_cost","capital_expenditure")}
        closing=f.balance+sum(commercial[k] for k in ("gate","tv","sponsors","prizes","commercial_income","international_income"))-wages-ops-youth-sum(commercial[k] for k in ("facility_cost","travel_cost","capital_expenditure"))
        ledger=SeasonAccount(team_id=tid,year=year,division=d,opening=f.balance,
                             wages=wages,operations=ops,operating_shock=shock,academy_cost=youth,transfers_in=0,transfers_out=0,closing=closing,**commercial)
        s.add(ledger);ledgers[tid]=ledger;f.balance=closing
        if tid in new:
            plan=SeasonBudget(team_id=tid,year=nxt,**make_plan(ledger,tier(region,gender,new[tid]),base,closing,debt_reserve.get(tid,0),recovery))
            s.add(plan);plans[tid]=plan
        if tid not in new:
            for p in list(roster):release(t,p,"retired" if (age(p,nxt) or 0)>=35 else "released")
            for prospect in prospects[tid]:prospect.status="released"
            continue
        if not roster or not exists:continue
        # Expiring agreements: keep the useful players; one weaker reserve may
        # leave without a fee per season. Preserve position and squad size.
        expiring=[p for p in roster if book.current[p.id].end_year<=nxt and (age(p,nxt) or 0)<35]
        weak=min((p for p in expiring if not p.is_titular),key=lambda p:p.overall or 0,default=None)
        if weak is not None and (weak.overall or 0)<before[tid]-3:
            pos,num=weak.position,weak.dorsal
            release(t,weak,"expired")
            free=next((a for a in agents[pos] if a.status=="available" and a.last_team_id!=tid and (a.player.overall or 0)>=(weak.overall or 0) and not (region=="PAL" and t.name.startswith("Athletic Club Hozkailu"))),None)
            if free and finances[tid].balance>debt_reserve.get(tid,0)+plans[tid].cash_reserve and tid not in blocked and can_recruit(free.player,weak,nxt,plans[tid],roster,book,wage(free.player,nxt,new[tid],region,gender)):
                p=free.player;book.hire(free,p,t,nxt,quote(t,p),num);roster.append(p)
            else:fill_vacancy(t,pos,num)
        for p in expiring:
            if p not in roster:continue
            book.end(p,nxt,"renewed")
            book.sign(p,t,nxt,quote(t,p))
            movement(p,"renewal",tid,tid)
        # Short academy pipeline: one or two new juniors (three in Malva), mature at 18.
        # Young first-team players develop, veterans decline; attributes follow overall.
        for player in roster:
            years=age(player,nxt) or 25
            change=rng.uniform(.5,2.4)+profiles[tid].training_level*.06 if years<=23 else rng.uniform(-.35,.55) if years<31 else rng.uniform(-2.3,-.6)
            for field in ("overall","pace","shooting","passing","defending"):
                v=getattr(player,field) or 50
                setattr(player,field,round(max(25,min(97,v+change)),1))
        for p in prospects[tid]:
            p.overall=round(min(p.potential,p.overall+rng.uniform(1,4)+profiles[tid].academy_level*.08),1)
        mature=[p for p in prospects[tid] if nxt-p.birth_year>=18]
        for p in mature:
            same=[x for x in roster if x.position==p.position and not x.is_titular]
            if len(roster)>=25 and same:
                weakest=min(same,key=lambda x:x.overall or 0)
                if p.overall+5<(weakest.overall or 0) and (age(weakest,nxt) or 0)<32:
                    p.status="released";continue
                num=weakest.dorsal;release(t,weakest,"released");graduate(t,p,num)
            elif len(roster)<25:graduate(t,p)
            else:p.status="released"
        for p in list(roster):
            if (age(p,nxt) or 0)>=35:
                pos,num=p.position,p.dorsal;release(t,p,"retired")
                fill_vacancy(t,pos,num)
        target=3 if t.city=="Malva" else 2 if d<=2 else 1
        if recovery:target=max(1,target-1)
        active_prospects=sum(p.status=="academy" for p in prospects[tid])
        for _ in range(min(target,max(0,6-active_prospects))):
            intake(t,nxt-rng.randint(15,17),rng.choice(POSITIONS))
    # Bounded scouting, one to three recruiting opportunities based on
    # resources, multiple sales only when a replacement is available.
    offers=defaultdict(list)
    for tid in sorted(new):
        t=teams[tid]
        if tid not in old or t.parent_team_id is not None:continue
        for p in rosters[tid]:
            if not p.is_titular and (age(p,nxt) or 99)<=30:
                offers[(p.position,new[tid])].append((tid,p))
    for arr in offers.values():arr.sort(key=lambda row:(-(row[1].overall or 0),row[0],row[1].id))
    sold=defaultdict(int); moved_players=set();max_div=max(new.values())
    order=sorted(new);rng.shuffle(order);order.sort(key=lambda i:new[i])
    for round_no in range(3):
        for tid in order:
            t=teams[tid];d=new[tid];f=finances[tid];base=tier(region,gender,d);plan=plans[tid]
            if tid not in old or tid in blocked or t.parent_team_id is not None or (region=="PAL" and t.name.startswith("Athletic Club Hozkailu")) or not rosters[tid]:continue
            attempts=1+int(plan.transfer_limit>=base*.20)+int(plan.transfer_limit>=base*.45)
            if round_no>=attempts:continue
            budget=available_transfer(plan,ledgers[tid],f.balance,debt_reserve.get(tid,0),base)
            if budget<=0:continue
            weak=min((p for p in rosters[tid] if not p.is_titular and p.id not in moved_players),key=lambda p:p.overall or 0,default=None)
            if weak is None:continue
            # Lower tiers can recruit surplus players from a neighbouring
            # higher tier too; no buying starters or moving a player twice.
            for seller,p in sorted((item for div in range(max(1,d-1),max_div+1) for item in offers[weak.position,div][:40]),key=lambda item:(-(item[1].overall or 0),item[0],item[1].id)):
                if seller==tid or sold[seller]>=2 or p.id in moved_players or p not in rosters[seller] or (p.overall or 0)<(weak.overall or 0)+(2 if d>=4 else 3):continue
                st=teams[seller]
                if t.club_id is not None and t.club_id==st.club_id:continue
                fee=transfer_price(p,nxt,tier(region,gender,new[seller]),value(p,nxt))
                if fee+book.severance(weak,nxt)>budget:continue
                if sum(x.position==p.position for x in rosters[seller])<2:continue
                if not can_recruit(p,weak,nxt,plan,rosters[tid],book,wage(p,nxt,d,region,gender)):continue
                number=weak.dorsal;release(t,weak,"released")
                oldnum=p.dorsal;rosters[seller].remove(p);p.team=t;p.dorsal=number;p.is_titular=False;rosters[tid].append(p)
                f.balance-=fee;finances[seller].balance+=fee
                ledgers[tid].transfers_out+=fee;ledgers[seller].transfers_in+=fee
                book.end(p,nxt,"transferred");book.sign(p,t,nxt,quote(t,p))
                movement(p,"transfer",seller,tid,fee)
                fill_vacancy(st,p.position,oldnum)
                sold[seller]+=1;moved_players.add(p.id);break
    for tid in ids:
        ledgers[tid].closing=finances[tid].balance
        if tid in new and rosters[tid]:
            delta=max(-3,min(3,(avg(rosters[tid])-before[tid])*.45))
            t=teams[tid];t.attack=max(25,min(99,t.attack+delta));t.defense=max(25,min(99,t.defense+delta))
    s.flush()
    # Reconcile players detached by the old administrative replacement logic.
    for pid,c in list(book.current.items()):
        p=s.get(Player,pid)
        if p is None:continue
        if not p.is_active or p.team_id!=c.team_id:
            t=teams.get(c.team_id)
            if t and (p.team_id is None or p.team_id==t.id):
                cost=book.release(p,t,nxt,"retired" if (age(p,nxt) or 0)>=35 else "released")
                ledgers[t.id].operations+=cost;finances[t.id].balance-=cost;ledgers[t.id].closing=finances[t.id].balance
            else:book.end(p,nxt,"terminated")
    s.add(MarketCycle(region=region,gender=gender,year=year));s.flush()
    from institution_management import review_institutions
    review_institutions(s,region,year,ids)
    issue_loans(s,region,gender,nxt,new,teams,rosters,finances,book,tier)
    return True
