"""Institutional ownership and insolvency. No historical result is deleted."""
from collections import defaultdict
from sqlalchemy import or_
from models import (Club,Team,Country,Competition,CompetitionType,Season,SeasonAccount,TeamFinance,
                    InstitutionFinance,InstitutionReview,TeamSeason,Standing,Match,MatchStatus,
                    PlayerLoan,AcademyProspect)
from player_contracts import ContractBook,get_age
from datetime import datetime

def ownership(club,baseline):
    # Known canonical ownership; don't invent links between independently named sections.
    if "Corona Dorada" in club.name:
        return InstitutionFinance(club_id=club.id,owner_type="magnate",owner_name="Consorcio de Pown Hills",owner_reserve=baseline*8,status="solvent",deficit_years=0)
    if club.name=="SC Porygon d'Illumis":
        return InstitutionFinance(club_id=club.id,owner_type="private",owner_name="Naria",owner_reserve=baseline*6,status="solvent",deficit_years=0)
    if club.name in ("JS Mozheim","Dragapult City FC","Coalossal Wanderers FC","Circhester Rovers FC"):
        reserve=baseline*4 if club.name in ("JS Mozheim","Dragapult City FC") else baseline//2
        return InstitutionFinance(club_id=club.id,owner_type="private",owner_name="Propiedad privada (simulada)",owner_reserve=reserve,status="solvent",deficit_years=0)
    return InstitutionFinance(club_id=club.id,owner_type="association",owner_name="Asamblea de socios",owner_reserve=0,status="solvent",deficit_years=0)

def distribute_dividends(state, participating, accounts, funds, refs, bank, arrears, contribution, control, nextdiv):
    """Optional payout to private owners only; no new debt or recycled rescue funds."""
    if (state.owner_type not in ("private","magnate") or state.status!="solvent" or
        state.deficit_years or bank or arrears or contribution or control.status!="clear" or
        any(funds[t.id].balance<0 for t in participating)):
        return 0
    from financial_control import result
    paid=0
    for t in participating:
        a,f=accounts[t.id],funds[t.id]
        if t.parent_team_id or not t.is_active or t.id not in nextdiv[t.gender]:continue
        # Cash reserve of two reference budgets, plus no distribution of capital
        # injections, debt, or asset sales: only a fraction of earned surplus.
        surplus=max(0,result(a)-a.capital_expenditure)
        # Protect the next year's already-promised payroll as well.
        reserve=max(refs[t.id]*2,(a.wages or 0)*2)
        amount=min(surplus//10,max(0,f.balance-reserve))
        if amount:
            a.dividends=(a.dividends or 0)+amount
            a.closing-=amount;f.balance-=amount;paid+=amount
    return paid

def review_institutions(s,region,year,ids):
    from club_management import tier,membership
    s.flush()
    country=s.query(Country).filter_by(code=region).one()
    teams=s.query(Team).filter_by(country_id=country.id).all()
    # Legacy Johto and other unattached squads get independent institutions.
    for t in teams:
        if t.id not in ids or t.club_id or t.parent_team_id:continue
        t.club=Club(country_id=t.country_id,name=t.name,city=t.city,founded=t.founded,is_active=t.is_active)
        s.add(t.club)
    s.flush()
    byid={t.id:t for t in teams}
    for t in teams:
        if t.id in ids and not t.club_id and t.parent_team_id:
            root=t
            seen=set()
            while root.parent_team_id in byid and root.id not in seen:
                seen.add(root.id);root=byid[root.parent_team_id]
            if root.club_id:t.club=root.club
    s.flush()
    groups=defaultdict(list)
    for t in teams:
        if t.club_id:groups[t.club_id].append(t)
    relevant={t.club_id for t in teams if t.id in ids and t.club_id}
    accounts={a.team_id:a for a in s.query(SeasonAccount).filter(SeasonAccount.year==year,SeasonAccount.team_id.in_(byid))}
    later={tid for tid, in s.query(SeasonAccount.team_id).filter(SeasonAccount.year>year,SeasonAccount.team_id.in_(byid)).distinct()}
    funds={f.team_id:f for f in s.query(TeamFinance).filter(TeamFinance.team_id.in_(byid))}
    states={x.club_id:x for x in s.query(InstitutionFinance).filter(InstitutionFinance.club_id.in_(relevant))}
    done={x.club_id for x in s.query(InstitutionReview).filter(InstitutionReview.club_id.in_(relevant),InstitutionReview.year==year)}
    nextdiv={g:membership(s,region,g,year+1) for g in ("M","F")}
    olddiv={g:membership(s,region,g,year) for g in ("M","F")}
    active_loans={i for l in s.query(PlayerLoan).filter_by(status="active") for i in (l.lender_id,l.borrower_id)}
    from financial_control import load_context,finance_club
    bank_loans,prior_controls,ownership_changes=load_context(s,relevant,byid,year)
    for cid in sorted(relevant-done):
        club=groups[cid][0].club
        if not club.is_active:continue
        participating=[t for t in groups[cid] if t.id in olddiv[t.gender] or t.id in nextdiv[t.gender]]
        if not participating or any(t.id not in accounts for t in participating):continue
        ac=[accounts[t.id] for t in participating]
        # A manually advanced branch may have closed later years before the other
        # catches up. Never mutate its current money or older closed accounts.
        if any(t.id in later for t in participating):
            balance=sum(a.closing for a in ac)
            s.add(InstitutionReview(club_id=cid,year=year,balance=balance,debt=max(0,-balance),
                    owner_funding=0,interest=0,status="deferred"))
            continue
        baseline=sum(tier(region,t.gender,accounts[t.id].division) for t in participating)
        state=states.get(cid)
        if state is None:
            state=ownership(club,baseline);s.add(state)
        # Charge interest on negative opening section cash (overdraft).
        interest=0;contribution=0
        for t in participating:
            a=accounts[t.id];f=funds[t.id]
            charge=max(0,-a.opening)//20
            a.debt_interest=charge;a.closing-=charge;f.balance-=charge;interest+=charge
        # Owners can rescue shortfalls, but not print unlimited money.
        if state.owner_type in ("magnate","private"):
            for t in sorted(participating,key=lambda t:t.id):
                a=accounts[t.id];f=funds[t.id]
                target=tier(region,t.gender,a.division)*(3 if club.name=="SC Porygon d'Illumis" or state.owner_type=="magnate" else 1)//2
                injection=max(0,min(target-f.balance,state.owner_reserve,baseline//2-contribution))
                f.balance+=injection;a.closing+=injection;a.owner_funding+=injection
                state.owner_reserve-=injection;contribution+=injection
        refs={t.id:tier(region,t.gender,accounts[t.id].division) for t in participating}
        balance,bank,arrears,extra,control=finance_club(s,club,state,year,participating,groups[cid],accounts,funds,baseline,refs,bank_loans,prior_controls.get(cid),ownership_changes.get(cid))
        contribution+=extra
        dividends=distribute_dividends(state,participating,accounts,funds,refs,bank,arrears,contribution,control,nextdiv)
        balance-=dividends;control.cash=balance
        debt=max(0,bank-balance)
        distressed=balance<0 or arrears>0
        state.deficit_years=state.deficit_years+1 if distressed else 0
        state.status="administration" if distressed and state.deficit_years>=2 else "debt" if debt else "solvent"
        review=InstitutionReview(club_id=cid,year=year,balance=balance,debt=debt,owner_funding=contribution,interest=interest+sum(accounts[t.id].bank_interest or 0 for t in participating),status=state.status)
        s.add(review)
        active=[t for t in participating if t.is_active and t.id in nextdiv[t.gender]]
        # Bottom-tier vacancy rule: only a standalone independent club whose
        # entire institution has one active team, and whose course hasn't begun.
        previous=s.query(InstitutionReview).filter_by(club_id=cid,year=year-1).first() if state.deficit_years==3 else None
        # One extra year when a genuine recovery is already working. Do not
        # forgive liabilities or permit endless postponement.
        from financial_control import result
        recovering=bool(previous and debt<previous.debt and sum(result(a) for a in ac)>0)
        if state.deficit_years>=3 and not recovering and debt>=baseline//2 and len(active)==1 and len([t for t in groups[cid] if t.is_active])==1:
            t=active[0];d=nextdiv[t.gender][t.id]
            if not t.parent_team_id and t.id not in active_loans and d>=2 and d==max(nextdiv[t.gender].values()):
                successor=refound(s,club,t,d,year,accounts[t.id],funds[t.id])
                if successor:
                    state.status=review.status="liquidated";review.successor_club_id=successor.id
                    review.balance=sum(funds[x.id].balance for x in participating)+sum(min(0,funds[x.id].balance) for x in groups[cid] if x not in participating and x.id in funds)
                    review.debt=max(0,bank-review.balance)
                    control.cash=review.balance
                    control.status="embargo";control.reason="Institución liquidada; pasivos históricos conservados"
                    for x in groups[cid]:
                        if x.id in bank_loans and bank_loans[x.id].status=="active":bank_loans[x.id].status="defaulted"
    s.flush()

def refound(s,club,old,division,year,account,fund):
    from club_management import tier,wage
    from seed_johto import make_team,make_players
    from seed_femenino import make_players_f
    nxt=year+1
    seasons=s.query(Season).join(Competition).filter(Competition.country_id==old.country_id,
        Competition.gender==old.gender,Season.name==str(nxt)).all()
    allids=[x.id for x in seasons]
    if s.query(Match.id).filter(Match.season_id.in_(allids),Match.status.in_([MatchStatus.FINISHED,MatchStatus.IN_PROGRESS])).first():return None
    safeids=[x.id for x in seasons if x.competition.type in (CompetitionType.LEAGUE,CompetitionType.CUP)]
    members=s.query(TeamSeason).filter(TeamSeason.team_id==old.id,TeamSeason.season_id.in_(allids)).all()
    if not members or any(x.season_id not in safeids for x in members):return None
    fixtures=s.query(Match).filter(Match.season_id.in_(allids),or_(Match.home_team_id==old.id,Match.away_team_id==old.id)).all()
    if any(x.season_id not in safeids or x.status!=MatchStatus.SCHEDULED or x.events for x in fixtures):return None
    standings=s.query(Standing).filter(Standing.team_id==old.id,Standing.season_id.in_(safeids)).all()
    if any(x.played for x in standings):return None
    name=f"{old.name} · Refundación {nxt}"
    successor=Club(country_id=old.country_id,name=name[:150],city=old.city,founded=nxt,is_active=True,
                   predecessor_club_id=club.id,status_note="Club independiente refundado; sin títulos ni deuda heredados.")
    t=make_team(successor.name,division,old.country,size="S")
    t.club=successor;t.city=old.city;t.territory=old.territory;t.gender=old.gender;t.founded=nxt;t.stadium=old.stadium
    s.add_all([successor,t]);s.flush()
    for m in members:m.team=t;m.is_promoted=False;m.is_relegated=False
    for row in standings:row.team=t
    for m in fixtures:
        if m.home_team_id==old.id:m.home_team=t
        if m.away_team_id==old.id:m.away_team=t
    book=ContractBook(s,[old.id])
    for p in list(old.players):
        if p.is_active:
            cost=book.release(p,old,nxt,"retired" if get_age(p,nxt)>=35 else "released")
            account.operations+=cost;account.closing-=cost;fund.balance-=cost
    for prospect in s.query(AcademyProspect).filter_by(team_id=old.id,status="academy"):prospect.status="released"
    old.is_active=False;club.is_active=False;club.last_division=division
    club.status_note=f"Disuelto por insolvencia al cierre de {year}; refundación independiente en {nxt}."
    players=make_players(t,division) if t.gender=="M" else make_players_f(t)
    if t.gender=="F":
        for p in players:
            for attr in ("overall","pace","shooting","passing","defending"):
                setattr(p,attr,max(25,min(99,getattr(p,attr)+(t.attack-75)*.65)))
    s.add_all(players);s.flush()
    newbook=ContractBook(s,[t.id])
    for p in players:
        if not p.birth_date:p.birth_date=datetime(nxt-22,1,1)
        newbook.sign(p,t,nxt,wage(p,nxt,division,old.country.code,t.gender))
    s.add(TeamFinance(team_id=t.id,balance=tier(old.country.code,t.gender,division)))
    s.flush()
    return successor


def administration_teams(s):
    from financial_control import embargoed_teams
    return embargoed_teams(s) | {tid for tid, in s.query(Team.id).join(InstitutionFinance,Team.club_id==InstitutionFinance.club_id).filter(InstitutionFinance.status.in_(["administration","liquidated"]))}
