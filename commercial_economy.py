"""Section-level commercial simulation, recorded once at domestic closing.
No already-closed season is reconstructed, and sporting results are immutable.
All amounts are fictional credits, not real football prices.
"""
from collections import defaultdict
import json,random
from sqlalchemy import func
from models import (CommercialProfile,Sponsorship,MatchReceipt,CommercialSeason,FifpClubSettlement,
                    FifpEdition,Country,Match,MatchStatus,MatchRound,Competition,CompetitionType,Season,Standing)
CAPACITY=(22000,10000,4800,2400,1200,700,450,300,220,160)
SIZE={"G":1.65,"M":1.0,"S":.67,"P":.45}
# Independent fictional women's markets. Strong traditions remain strong.
WOMEN_MARKET={"JHT":.82,"KNT":.85,"HON":.86,"SIN":.86,"TES":1.0,"KAL":.97,"ALO":.80,"GAL":.96,"PAL":1.0}
def market_factor(region,gender):
    return WOMEN_MARKET.get(region,1.0) if gender=="F" else 1.0
def clamp(x,a,b):return max(a,min(b,x))
def reference_capacity(region,gender,d):
    v=CAPACITY[min(max(1,d),len(CAPACITY))-1]
    if region=="ALO":v*=.30
    if gender=="F":v*= (.85 if region=="TES" else .75 if region=="PAL" else .50)*market_factor(region,gender)**.5
    return max(100,int(v))
def initial_profile(t,region,gender,d,year):
    size=SIZE.get(t.size,1.0)
    power=(float(t.attack or 50)+float(t.defense or 50))/2
    if t.size is None:size=clamp(.6+power/100,.65,1.6)
    rep=clamp(38+(power-50)*.58-3*(d-1)+(size-1)*12,8,92)
    if t.parent_team_id:size*=.55;rep*=.65
    cap=max(80,round(reference_capacity(region,gender,d)*size/25)*25)
    supporters=max(30,int(cap*(.55+rep/130)))
    return CommercialProfile(team_id=t.id,reputation=round(rep,2),supporters=supporters,capacity=cap,
        condition=85,training_level=max(1,5-(d-1)//2),academy_level=min(6,max(1,4-(d-1)//2)+(1 if t.city=="Malva" else 0)),first_year=year)
def ticket_price(region,gender,d,base):
    return max(1,min(30,round(base*.38*market_factor(region,gender)**1.5/(reference_capacity(region,gender,d)*.70*15))))
def settle_international(s,region,gender,year,old,profiles,tier):
    # Edition Y+1 is played after domestic course Y in the global runner.
    # If played later, pay it at the next available closing, once per team.
    result=defaultdict(int)
    first=min((p.first_year for p in profiles.values()),default=year)
    editions=s.query(FifpEdition).filter(FifpEdition.kind=="clubs",FifpEdition.gender==gender,
        FifpEdition.year>=first+1,FifpEdition.year<=year+1).all()
    if not editions:return result
    paid={(e,t) for e,t in s.query(FifpClubSettlement.edition_id,FifpClubSettlement.team_id).filter(
        FifpClubSettlement.edition_id.in_([e.id for e in editions]),FifpClubSettlement.team_id.in_(old))}
    for e in editions:
        amounts=defaultdict(int)
        for key,tr in json.loads(e.payload).get("tournaments",{}).items():
            factor={"CL":1.0,"IL":.62,"CO":.38,"SC":.22}.get(key,0)
            if not factor:continue
            local={t["id"] for t in tr.get("entrants",[]) if t.get("region")==region and t["id"] in old}
            ref=tier(region,gender,1)
            for tid in local:
                if e.year<profiles[tid].first_year+1:continue
                amount=ref*.095
                for m in tr.get("matches",[]):
                    if tid not in (m.get("home"),m.get("away")):continue
                    own=m["home_score"] if m["home"]==tid else m["away_score"]
                    opp=m["away_score"] if m["home"]==tid else m["home_score"]
                    amount+=ref*(.012+(.018 if own>opp else .007 if own==opp else 0))
                if tr.get("champion")==tid:amount+=ref*.16
                elif tr.get("runner_up")==tid:amount+=ref*.075
                amounts[tid]+=int(amount*factor)
        for tid,amount in amounts.items():
            if (e.id,tid) in paid:continue
            s.add(FifpClubSettlement(edition_id=e.id,team_id=tid,account_year=year,amount=amount));result[tid]+=amount
    return result

def prepare(s,region,gender,year,old,new,teams,tier):
    ids=set(old)|set(new)
    profiles={p.team_id:p for p in s.query(CommercialProfile).filter(CommercialProfile.team_id.in_(ids))}
    for tid in sorted(ids):
        if tid not in profiles:
            profiles[tid]=initial_profile(teams[tid],region,gender,old.get(tid,new.get(tid)),year if tid in old else year+1)
            s.add(profiles[tid])
    contracts={sp.team_id:sp for sp in s.query(Sponsorship).filter(Sponsorship.team_id.in_(old),
                   Sponsorship.start_year<=year,Sponsorship.end_year>year).order_by(Sponsorship.start_year)}
    metrics=defaultdict(lambda:{"gate":0,"attendance":0,"home_matches":0,"travel":0,"cup_prize":0})
    standings={tid:(pts,played) for tid,pts,played in s.query(Standing.team_id,func.sum(Standing.points),func.sum(Standing.played))
        .join(Season).join(Competition).join(Country).filter(Country.code==region,Competition.gender==gender,
        Competition.type==CompetitionType.LEAGUE,Season.name==str(year)).group_by(Standing.team_id)}
    matches=s.query(Match.id,Match.home_team_id,Match.away_team_id,Match.notes,Match.round,Match.home_score,Match.away_score,Competition.type).select_from(Match).join(Season,Match.season_id==Season.id).join(Competition,Season.competition_id==Competition.id).join(Country,Competition.country_id==Country.id).filter(
         Country.code==region,Competition.gender==gender,Season.name==str(year),Match.status==MatchStatus.FINISHED).yield_per(1000)
    # Receipt insertions batched to avoid a large ORM identity map.
    batch=[]
    for mid,h,a,note,round_,hs,aws,comp in matches:
        if h not in old or a not in old:continue
        hp,ap=profiles[h],profiles[a]
        base=tier(region,gender,old[h])
        neutral="|neutral|" in (note or "") or comp==CompetitionType.SUPERCOPA
        cup=comp!=CompetitionType.LEAGUE or round_==MatchRound.PLAYOFF_ROUND
        capacity=max(hp.capacity,ap.capacity) if neutral else hp.capacity
        rng=random.Random(f"attendance:{region}:{gender}:{year}:{mid}")
        derby=bool(teams[h].city and teams[h].city==teams[a].city and h!=a)
        demand=(hp.supporters*(.55+.0035*hp.reputation)+ap.supporters*(.18 if neutral else .055))
        # A relegated giant retains its ground and fans but cannot attract
        # first-division demand indefinitely. Prestige offsets part of the fall.
        div=old[h]
        appeal=max(.48,1-.075*(div-1))
        demand*=appeal*market_factor(region,gender)**.5
        demand*= (1.20 if derby else 1)*(1.13 if cup else 1)*rng.uniform(.83,1.16)*(.80+.002*hp.condition)
        attendance=clamp(int(demand),0,capacity)
        price=ticket_price(region,gender,old[h],base)
        gross=attendance*price
        away_share=gross//2 if neutral else gross*2//5 if cup else 0
        home_share=gross-away_share
        batch.append(dict(match_id=mid,capacity=capacity,attendance=attendance,ticket_price=price,gross=gross,home_share=home_share,away_share=away_share,neutral=neutral))
        metrics[h]["gate"]+=home_share;metrics[a]["gate"]+=away_share
        if not neutral:
            metrics[h]["attendance"]+=attendance;metrics[h]["home_matches"]+=1
        # Travel costs are capped per match by the visitor's own reference budget.
        same=teams[h].city==teams[a].city
        metrics[a]["travel"]+=int(tier(region,gender,old[a])*(.00045 if same else .0018))
        if neutral:metrics[h]["travel"]+=int(base*.0018)
        if comp in (CompetitionType.CUP,CompetitionType.SUPERCOPA) and round_==MatchRound.FINAL:
            if hs==aws:
                from re import search
                p=search(r"\|pen\|(\d+)-(\d+)\|",note or "")
                if p:hs,aws=map(int,p.groups())
            if hs!=aws:
                winner,loser=(h,a) if hs>aws else (a,h)
                metrics[winner]["cup_prize"]+=int(tier(region,gender,1)*.012)
                metrics[loser]["cup_prize"]+=int(tier(region,gender,1)*.005)
        if len(batch)>=1000:s.bulk_insert_mappings(MatchReceipt,batch);batch=[]
    if batch:s.bulk_insert_mappings(MatchReceipt,batch)
    s.flush()
    international=settle_international(s,region,gender,year,old,profiles,tier)
    return profiles,contracts,metrics,standings,international

def estimate_sponsor(t,p,region,gender,d,year,base):
    rng=random.Random(f"sponsor:{region}:{gender}:{t.id}:{year}")
    fee=int(base*(.29+p.reputation*.0025+(.15 if "Corona Dorada" in t.name else 0))*market_factor(region,gender)*rng.uniform(.90,1.10))
    # One fixed annual value for the term, with fixed performance bonus.
    names=("Comercio regional","Electrodomésticos Prisma","Red de Transportes Regional","Mutual Deportiva","Grupo Comercial Horizonte")
    name=f"{rng.choice(names)} · {t.city or t.country.name}"
    return Sponsorship(team_id=t.id,name=name,start_year=year,end_year=year+rng.randint(2,3),annual_fee=fee,bonus=fee//10)

def annual(s,t,p,sp,metrics,record,international,region,gender,year,d,next_d,base,opening,wages,youth,ops,tier,blocked=False):
    pts,played=record or (0,0)
    ppg=pts/max(1,played)
    if sp is None:
        sp=estimate_sponsor(t,p,region,gender,d,year,base);s.add(sp);s.flush([sp])
    bonus=sp.bonus if (next_d is not None and next_d<d) or (played and ppg>=2.1) else 0
    tv=int(base*(.34+.055*clamp(ppg,0,3)/3)*market_factor(region,gender))
    prize=int(base*.20*clamp(ppg/2.5,0,1))+metrics["cup_prize"]
    commercial=int(base*market_factor(region,gender)*(.035+.065*p.reputation/100)*clamp(p.supporters/max(1,reference_capacity(region,gender,d)),.25,2.0))
    facility=int(base*(.025+.009*(p.training_level+p.academy_level))+p.capacity*(2.25+max(0,80-p.condition)*.035))
    travel=min(metrics["travel"],int(base*.12))
    sponsor=sp.annual_fee+bonus
    cash=opening+metrics["gate"]+tv+sponsor+prize+commercial+international-wages-youth-ops-facility-travel
    demand=metrics["attendance"]/max(1,metrics["home_matches"]*p.capacity)
    rep_change=clamp((ppg-1.35)*1.4,-2,2.5) if played else 0
    rep_change+=2 if next_d is not None and next_d<d else -1.5 if next_d is not None and next_d>d else 0
    rep_change+=min(2,international/max(1,tier(region,gender,1)) * 4)
    nr=round(clamp(p.reputation+rep_change,5,100),2)
    growth=clamp(rep_change*.023+.007,-.08,.09)
    target=reference_capacity(region,gender,next_d or d)*SIZE.get(t.size,1.0)*(.75+nr/100)
    # Loyal supporters change only gradually, while demand reflects division.
    ns=max(25,int(p.supporters*(1+growth)*.96+target*.04))
    # Wear is slow. One discretionary project per year, only out of free cash.
    cap=p.capacity;condition=max(35,p.condition-3);training=p.training_level;academy=p.academy_level
    investment=None;cost=0
    reserve=max(tier(region,gender,next_d or d)*1.5,wages*.8)
    if next_d is not None and not blocked and (cash-opening>0 or cash>reserve*2) and cash>reserve:
        if condition<75:investment="renovation";cost=max(2000,int(base*.18+p.capacity*5));condition=min(100,condition+15)
        elif demand>=.80 and p.supporters>=p.capacity*1.12 and cap<100000:
            investment="expansion";cost=max(3000,int(base*.32+cap*11));cap=min(100000,cap+max(25,int(cap*.12/25)*25))
        elif training<8 and (training<=academy or academy>=8):
            investment="training";cost=max(2000,int(base*(.18+.045*training)));training+=1
        elif academy<8:
            investment="academy";cost=max(2000,int(base*(.18+.045*academy)));academy+=1
        if cost>cash-reserve:investment=None;cost=0;cap=p.capacity;condition=max(35,p.condition-3);training=p.training_level;academy=p.academy_level
    detail=CommercialSeason(team_id=t.id,year=year,capacity=p.capacity,supporters=p.supporters,reputation=p.reputation,
        home_matches=metrics["home_matches"],attendance=metrics["attendance"],ticket_price=ticket_price(region,gender,d,base),
        sponsor_id=sp.id,sponsor_bonus=bonus,investment=investment,investment_cost=cost,next_capacity=cap,
        next_reputation=nr,next_supporters=ns,next_condition=condition,next_training=training,next_academy=academy)
    s.add(detail)
    p.capacity=cap;p.reputation=nr;p.supporters=ns;p.condition=condition;p.training_level=training;p.academy_level=academy
    return dict(gate=metrics["gate"],tv=tv,sponsors=sponsor,prizes=prize,commercial_income=commercial,
                international_income=international,facility_cost=facility,travel_cost=travel,capital_expenditure=cost)
