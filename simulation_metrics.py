"""Read-only season snapshots for the isolated longitudinal lab."""
import json
from collections import Counter, defaultdict
from statistics import median
from sqlalchemy import func
from models import (Country, Team, Club, Season, Competition, CompetitionType, TeamSeason,
    Standing, Match, MatchStatus, MatchRound, MatchReceipt, SeasonAccount, CommercialSeason,
    SeasonBudget, BankLoan, OwnershipChange, InstitutionReview, FinancialControl, PlayerMovement, FifpEdition, Player, FreeAgent, AcademyProspect)

INCOME = ("gate","tv","sponsors","prizes","commercial_income","international_income")
COSTS = ("wages","operations","academy_cost","facility_cost","travel_cost","capital_expenditure")
WATCH = ("CA Trigal","Radio Trigal","Fauces","Corona Dorada","Salamence","FC Leudal",
         "Athletic Club Hozkailu","Olympique de Batisques","Sporting Dragonite","Dépor Olívico","Deportivo Olívico")
def total(rows, fields):
    return sum((getattr(a,k) or 0) for a in rows for k in fields)

def snapshot(s, year):
    teams={t.id:(c,t.gender,t.name,t.parent_team_id) for t,c in s.query(Team,Country.code).join(Country,Team.country_id==Country.id)}
    clubs={cid:(name,region) for cid,name,region in s.query(Club.id,Club.name,Country.code).join(Country,Club.country_id==Country.id)}
    club_regions={cid:region for cid,(_,region) in clubs.items()}
    accounts=s.query(SeasonAccount).filter_by(year=year).all()
    inaugural={tid for tid, in s.query(Team.id).join(Country).filter(
        Country.code=="JHT",Team.gender=="F",Team.founded==year+1)}
    groups=defaultdict(list)
    for a in accounts:
        r,g,*_=teams[a.team_id]
        if a.team_id not in inaugural:groups[r,g,a.division].append(a)
    commercial={a.team_id:a for a in s.query(CommercialSeason).filter_by(year=year)}
    debts=dict(s.query(BankLoan.team_id,func.sum(BankLoan.outstanding)).group_by(BankLoan.team_id))
    plans={a.team_id:a for a in s.query(SeasonBudget).filter_by(year=year+1)}
    categories=[]
    errors=sum(a.opening+total([a],INCOME+("transfers_in","owner_funding","bank_draw"))-
        total([a],COSTS+("transfers_out","debt_interest","bank_principal","bank_interest","dividends"))!=a.closing
        for a in accounts if a.team_id in inaugural)
    for (r,g,d), rows in sorted(groups.items()):
        cash=[a.closing for a in rows]
        receipts=[commercial[a.team_id] for a in rows if a.team_id in commercial]
        income=total(rows,INCOME)
        wages=total(rows,("wages",))
        attendance=sum(a.attendance for a in receipts)
        games=sum(a.home_matches for a in receipts)
        for a in rows:
            expected=a.opening+total([a],INCOME+("transfers_in","owner_funding","bank_draw"))-total([a],COSTS+("transfers_out","debt_interest","bank_principal","bank_interest","dividends"))
            errors+=int(expected!=a.closing)
        categories.append(dict(region=r,gender=g,division=d,teams=len(rows),cash_sum=sum(cash),
            cash_mean=round(sum(cash)/len(cash),2),cash_median=median(cash),negative=sum(v<0 for v in cash),
            top3_cash_share=round(100*sum(sorted((max(0,v) for v in cash),reverse=True)[:3])/sum(max(0,v) for v in cash),2) if any(v>0 for v in cash) else None,
            dividends=total(rows,("dividends",)),operating_shocks=total(rows,("operating_shock",)),
            income=income,wages=wages,expenses=total(rows,COSTS),wage_ratio=round(100*wages/income,2) if income else None,
            transfer_income=total(rows,("transfers_in",)),transfer_cost=total(rows,("transfers_out",)),
            bank_debt=sum(debts.get(a.team_id,0) or 0 for a in rows),
            bank_draw=total(rows,("bank_draw",)),bank_principal=total(rows,("bank_principal",)),bank_interest=total(rows,("bank_interest",)),
            capital_expenditure=total(rows,("capital_expenditure",)),facility_cost=total(rows,("facility_cost",)),
            expected_revenue=sum(plans[a.team_id].expected_revenue for a in rows if a.team_id in plans),
            payroll_budget=sum(plans[a.team_id].payroll_limit for a in rows if a.team_id in plans),
            transfer_budget=sum(plans[a.team_id].transfer_limit for a in rows if a.team_id in plans),
            cash_reserve=sum(plans[a.team_id].cash_reserve for a in rows if a.team_id in plans),
            cash_to_income=round(sum(cash)/income,2) if income else None,owner_funding=total(rows,("owner_funding",)),
            attendance=attendance,home_games=games,average_attendance=round(attendance/games,1) if games else None))
    institutions=defaultdict(Counter)
    institutional_events=[]
    for a in s.query(InstitutionReview).filter_by(year=year):
        institutions[club_regions[a.club_id]][a.status]+=1
        if a.successor_club_id:institutions[club_regions[a.club_id]]["refundations"]+=1
        if a.status not in ("solvent","deferred") or a.successor_club_id:
            institutional_events.append(dict(region=club_regions[a.club_id],club=clubs[a.club_id][0],club_id=a.club_id,
                kind=a.status,balance=a.balance,debt=a.debt,successor=clubs.get(a.successor_club_id,(None,None))[0]))
    for a in s.query(FinancialControl).filter_by(year=year):
        institutions[club_regions[a.club_id]]["control_"+a.status]+=1
        if a.status!="clear":institutional_events.append(dict(region=club_regions[a.club_id],club=clubs[a.club_id][0],
            club_id=a.club_id,kind="control_"+a.status,reason=a.reason,balance=a.cash))
    for a in s.query(OwnershipChange).filter_by(year=year):
        institutions[club_regions[a.club_id]]["ownership_changes"]+=1
        institutional_events.append(dict(region=club_regions[a.club_id],club=clubs[a.club_id][0],club_id=a.club_id,
            kind="ownership_change",previous_owner=a.previous_owner,new_owner=a.new_owner))
    leagues=s.query(Season.id,Competition.division,Country.code,Competition.gender,Competition.name,Competition.short_name).select_from(Season).join(Competition,Season.competition_id==Competition.id).join(Country,Competition.country_id==Country.id).filter(Season.name==str(year),Competition.type==CompetitionType.LEAGUE).all()
    seasonmap={x.id:x for x in leagues}
    next_members=defaultdict(set)
    for tid,div in s.query(TeamSeason.team_id,Competition.division).select_from(TeamSeason).join(Season,TeamSeason.season_id==Season.id).join(Competition,Season.competition_id==Competition.id).filter(Season.name==str(year+1),Competition.type==CompetitionType.LEAGUE):
        next_members[tid].add(div)
    current=defaultdict(set)
    if seasonmap:
        for tid,sid in s.query(TeamSeason.team_id,TeamSeason.season_id).filter(TeamSeason.season_id.in_(seasonmap)):
            current[tid].add(seasonmap[sid].division)
    movements=defaultdict(Counter)
    for tid,ds in current.items():
        if len(ds)!=1 or len(next_members[tid])!=1:continue
        old,new=min(ds),min(next_members[tid])
        r,g,*_=teams[tid]
        if new<old:movements[r,g]["promoted"]+=1
        elif new>old:movements[r,g]["relegated"]+=1
    champions=[]
    for st in s.query(Standing).filter(Standing.season_id.in_(seasonmap),Standing.position==1):
        x=seasonmap[st.season_id]
        if x.division!=1:continue
        if x.code=="ALO" and x.short_name not in ("championship","women:league"):continue
        champions.append(dict(region=x.code,gender=x.gender,competition=x.name,team=teams[st.team_id][2],kind="league"))
    from kanto import winner
    for m,c,g,n in s.query(Match,Country.code,Competition.gender,Competition.name).select_from(Match).join(Season,Match.season_id==Season.id).join(Competition,Season.competition_id==Competition.id).join(Country,Competition.country_id==Country.id).filter(Season.name==str(year),Match.status==MatchStatus.FINISHED,Competition.type.in_((CompetitionType.CUP,CompetitionType.SUPERCOPA)),Match.round==MatchRound.FINAL):
        if m.round.value.lower()!="final":continue
        w=winner(m)
        if w:champions.append(dict(region=c,gender=g,competition=n,team=w.name,kind="league" if c=="ALO" and n=="Campeonato de Alola" else "cup"))
    for edition in s.query(FifpEdition).filter_by(year=year+1):
        for key,t in json.loads(edition.payload)["tournaments"].items():
            for x in t["entrants"]:
                if x["id"]==t["champion"]:
                    champions.append(dict(region=x["region"],gender=edition.gender,competition=key,team=x["name"],kind=edition.kind))
    market=defaultdict(Counter)
    for a in s.query(PlayerMovement).filter_by(year=year+1):
        tid=a.to_team_id or a.from_team_id
        if tid not in teams:continue
        r,g,*_=teams[tid]
        market[r,g][a.kind]+=1
        market[r,g]["fees"]+=a.fee or 0
        if a.kind in ("transfer","international_transfer"):market[r,g]["transfer_fees"]+=a.fee or 0
        elif a.kind in ("released","expired","retired"):market[r,g]["severance"]+=a.fee or 0
    watched=[]
    for a in accounts:
        r,g,name,parent=teams[a.team_id]
        if not parent and any(x.casefold() in name.casefold() for x in WATCH):
            watched.append(dict(region=r,gender=g,team=name,division=a.division,next_division=min(next_members[a.team_id],default=None),cash=a.closing,wages=a.wages))
    pending=s.query(Match).join(Season).join(Competition).filter(Season.name==str(year),Competition.type==CompetitionType.LEAGUE,Match.status!=MatchStatus.FINISHED).count()
    receipts_bad=s.query(MatchReceipt).join(Match,MatchReceipt.match_id==Match.id).join(Season,Match.season_id==Season.id).filter(Season.name==str(year), (MatchReceipt.home_share+MatchReceipt.away_share!=MatchReceipt.gross)|(MatchReceipt.attendance>MatchReceipt.capacity)).count()
    # Roster census after the closing window (the incoming season), not historic rosters.
    census=defaultdict(Counter)
    for tid,birth,overall in s.query(Player.team_id,Player.birth_date,Player.overall).filter(Player.is_active==True,Player.team_id!=None):
        if tid not in teams or not next_members[tid]:continue
        r,g,*_=teams[tid]; row=census[r,g];row["registered"]+=1
        if birth:row["age_sum"]+=year+1-birth.year;row["ages"]+=1
        if overall is not None:row["overall_sum"]+=overall;row["ratings"]+=1
    for r,g,available,birth in s.query(FreeAgent.region,FreeAgent.gender,FreeAgent.available_year,Player.birth_date).join(Player).filter(FreeAgent.status=="available"):
        row=census[r,g];row["free_agents"]+=1
        row["free_years"]+=max(0,year+1-available)
        if birth:row["free_age_sum"]+=year+1-birth.year;row["free_ages"]+=1
        if year+1-available>=3:row["free_long_term"]+=1
    for tid,n in s.query(AcademyProspect.team_id,func.count()).filter_by(status="academy").group_by(AcademyProspect.team_id):
        if tid in teams:
            r,g,*_=teams[tid];census[r,g]["academy_prospects"]+=n
    demographics=[dict(region=r,gender=g,registered=v["registered"],free_agents=v["free_agents"],
        academy_prospects=v["academy_prospects"],
        average_free_agent_years=round(v["free_years"]/v["free_agents"],2) if v["free_agents"] else None,
        average_free_agent_age=round(v["free_age_sum"]/v["free_ages"],2) if v["free_ages"] else None,
        free_agents_3plus_years=v["free_long_term"],average_age=round(v["age_sum"]/v["ages"],2) if v["ages"] else None,
        average_overall=round(v["overall_sum"]/v["ratings"],2) if v["ratings"] else None) for (r,g),v in sorted(census.items())]
    from johto_women import league_seasons
    next_women=league_seasons(s,year+1)
    prior_women=league_seasons(s,year)
    expansion=[]
    for d,season in next_women.items():
        for ts in season.team_seasons:
            t=ts.team
            if t.founded==year+1:
                expansion.append(dict(team=t.name,club=t.club.name if t.club else t.name,division=d,
                    kind="section" if t.club and any(x.gender=="M" for x in t.club.teams) else "independent",
                    refundation=bool(t.club and t.club.predecessor_club_id)))
    women=dict(divisions={d:len(season.team_seasons) for d,season in next_women.items()},
        new_divisions=sorted(set(next_women)-set(prior_women)),foundations=expansion)
    return dict(year=year,categories=categories,demographics=demographics,johto_women=women,institutional_events=institutional_events,institutions=[dict(region=r,**v) for r,v in sorted(institutions.items())],
        movements=[dict(region=r,gender=g,**v) for (r,g),v in sorted(movements.items())],
        market=[dict(region=r,gender=g,**v) for (r,g),v in sorted(market.items())],
        champions=champions,watched=watched,checks=dict(account_mismatches=errors,pending_league_matches=pending,receipt_mismatches=receipts_bad))
