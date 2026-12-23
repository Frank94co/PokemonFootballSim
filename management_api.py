from pathlib import Path
from fastapi import APIRouter,HTTPException,Query
from fastapi.responses import HTMLResponse
from models import *
from club_management import age,value,wage,membership
from player_names import REGION_NAMES
from ui_theme import themed_page
from sqlalchemy import or_
from interregional_market import window_status,run_window
from kanto_api import REGIONAL_WRITE_LOCK
from player_contracts import get_age

def router_management(engine):
    r=APIRouter()
    @r.get("/gestion",response_class=HTMLResponse)
    def page(region:str="FIFP"):
        return themed_page(Path(__file__).with_name("management.html").read_text(encoding="utf8"),region if region in REGION_NAMES else "FIFP")
    @r.get("/api/management/teams")
    def teams(region:str="",gender:str="M",q:str="",offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=100)):
        with get_session(engine) as s:
            query=s.query(Team,Country.code).join(Country).filter(Team.gender==gender)
            if region:query=query.filter(Country.code==region)
            if q:query=query.filter(Team.name.ilike("%"+q+"%"))
            total=query.count()
            return {"total":total,"teams":[{"id":t.id,"name":t.name,"city":t.city,"region":code,"active":t.is_active} for t,code in query.order_by(Team.name,Team.id).offset(offset).limit(limit)]}
    @r.get("/api/management/team/{tid}")
    def profile(tid:int):
        with get_session(engine) as s:
            t=s.get(Team,tid)
            if not t:raise HTTPException(404,"Equipo no encontrado")
            region=t.country.code
            course=s.query(Season.name,Competition.division).join(TeamSeason,TeamSeason.season_id==Season.id).join(Competition,Competition.id==Season.competition_id).filter(TeamSeason.team_id==tid,Competition.type==CompetitionType.LEAGUE).order_by(Season.name.desc()).first()
            year=int(course[0]) if course else datetime.now().year;div=course[1] if course else 1
            f=s.get(TeamFinance,tid)
            accounts=s.query(SeasonAccount).filter_by(team_id=tid).order_by(SeasonAccount.year.desc()).all()
            prospect=s.query(AcademyProspect).filter_by(team_id=tid).order_by(AcademyProspect.intake_year.desc(),AcademyProspect.id.desc()).all()
            rows=s.query(PlayerMovement).filter(or_(PlayerMovement.from_team_id==tid,PlayerMovement.to_team_id==tid)).order_by(PlayerMovement.year.desc(),PlayerMovement.id.desc()).limit(200).all()
            names={x.id:x.name for x in s.query(Team).filter(Team.id.in_({i for m in rows for i in (m.from_team_id,m.to_team_id) if i}))}
            contracts=s.query(PlayerContract).filter_by(team_id=tid).order_by(PlayerContract.start_year.desc(),PlayerContract.id.desc()).all()
            loanrows=s.query(PlayerLoan).filter(or_(PlayerLoan.lender_id==tid,PlayerLoan.borrower_id==tid)).order_by(PlayerLoan.start_year.desc(),PlayerLoan.id.desc()).all()
            active_loans={l.player_id:l for l in loanrows if l.status=="active" and l.borrower_id==tid}
            borrowed=s.query(PlayerContract).filter(PlayerContract.player_id.in_(active_loans),PlayerContract.status=="active").all()
            current={c.player_id:c for c in contracts+borrowed if c.status=="active"}
            allnames={x.id:x.name for x in s.query(Team).filter(Team.id.in_({i for l in loanrows for i in (l.lender_id,l.borrower_id)}))}
            def asdict(a):return {c.name:getattr(a,c.name) for c in a.__table__.columns if c.name!="id"}
            institution=None
            if t.club:
                club=t.club
                finance=s.get(InstitutionFinance,club.id)
                sections=s.query(Team,TeamFinance).outerjoin(TeamFinance,TeamFinance.team_id==Team.id).filter(Team.club_id==club.id).all()
                live=[(x,f) for x,f in sections if x.is_active] or sections
                balance=sum(f.balance for x,f in live if f is not None)+sum(min(0,f.balance) for x,f in sections if (x,f) not in live and f is not None)
                history=s.query(InstitutionReview).filter_by(club_id=club.id).order_by(InstitutionReview.year.desc()).all()
                bankrows=s.query(BankLoan).filter(BankLoan.team_id.in_([x.id for x,f in sections])).order_by(BankLoan.start_year.desc()).all()
                bnames={x.id:x.name for x,f in sections}
                paymentrows=s.query(BankPayment).filter(BankPayment.loan_id.in_([x.id for x in bankrows])).order_by(BankPayment.year.desc()).all()
                controls=s.query(FinancialControl).filter_by(club_id=club.id).order_by(FinancialControl.year.desc()).all()
                changes=s.query(OwnershipChange).filter_by(club_id=club.id).order_by(OwnershipChange.year.desc()).all()
                from financial_control import debt_totals
                bank,arrears=debt_totals(bankrows)
                institution={"bank_debt":bank,"arrears":arrears,
                    "bank_loans":[dict(asdict(l),id=l.id,team=bnames.get(l.team_id)) for l in bankrows],
                    "bank_payments":[asdict(p) for p in paymentrows],
                    "ownership_changes":[asdict(c) for c in changes],"controls":[asdict(c) for c in controls],
                    "name":club.name,"owner":finance.owner_name if finance else None,"owner_type":finance.owner_type if finance else None,
                    "reserve":finance.owner_reserve if finance else None,"status":finance.status if finance else None,"deficit_years":finance.deficit_years if finance else 0,
                    "balance":balance if any(f is not None for x,f in live) else None,"debt":max(0,bank-balance),
                    "predecessor":club.predecessor.name if club.predecessor else None,
                    "sections":[{"id":x.id,"name":x.name,"gender":x.gender,"active":x.is_active,"balance":f.balance if f else None} for x,f in sections],
                    "reviews":[{"year":h.year,"balance":h.balance,"debt":h.debt,"funding":h.owner_funding,"interest":h.interest,"status":h.status,
                     "successor":s.get(Club,h.successor_club_id).name if h.successor_club_id else None} for h in history]}
            cp=s.get(CommercialProfile,tid)
            commercial=None
            if cp:
                season_metrics=s.query(CommercialSeason).filter_by(team_id=tid).order_by(CommercialSeason.year.desc()).all()
                sponsorships=s.query(Sponsorship).filter_by(team_id=tid).order_by(Sponsorship.start_year.desc()).all()
                sponsor_names={sp.id:sp.name for sp in sponsorships}
                settlements=s.query(FifpClubSettlement,FifpEdition.year).join(FifpEdition,FifpEdition.id==FifpClubSettlement.edition_id).filter(FifpClubSettlement.team_id==tid).order_by(FifpEdition.year.desc()).all()
                commercial={"profile":asdict(cp),"sponsorships":[asdict(sp) for sp in sponsorships],
                    "seasons":[dict(asdict(x),sponsor=sponsor_names.get(x.sponsor_id),average_attendance=round(x.attendance/max(1,x.home_matches)),occupancy=round(100*x.attendance/max(1,x.capacity*x.home_matches),1)) for x in season_metrics],
                    "fifp":[{"edition":edition,"account_year":x.account_year,"amount":x.amount} for x,edition in settlements]}
            return {"id":tid,"name":t.name,"city":t.city,"stadium":t.stadium,"founded":t.founded,"region":region,"gender":t.gender,
                "year":year,"division":div,"active":t.is_active,"parent":t.parent_team.name if t.parent_team else None,
                "institution":t.club.name if t.club else t.name,"history":t.club.status_note if t.club else None,"attack":t.attack,"defense":t.defense,
                "commercial":commercial,"institution_finance":institution,"loans":[dict(asdict(l),player=s.get(Player,l.player_id).full_name,lender=allnames.get(l.lender_id),borrower=allnames.get(l.borrower_id)) for l in loanrows],
                "balance":f.balance if f else None,"accounts":[asdict(x) for x in accounts],
                "budgets":[asdict(x) for x in s.query(SeasonBudget).filter_by(team_id=tid).order_by(SeasonBudget.year.desc())],
                "players":[{"id":p.id,"name":p.full_name,"number":p.dorsal,"position":p.position,"age":age(p,year),"overall":p.overall,"nationality":p.nationality,
                            "value":value(p,year),"wage":active_loans[p.id].borrower_wage if p.id in active_loans else current[p.id].annual_wage if p.id in current else wage(p,year,div,region,t.gender),"loan_from":allnames.get(active_loans[p.id].lender_id) if p.id in active_loans else None,"contract":asdict(current[p.id]) if p.id in current else None} for p in sorted(t.players,key=lambda x:x.dorsal or 999) if p.is_active],
                "contracts":[dict(asdict(c),player_id=c.player_id) for c in contracts],"academy":[asdict(x) for x in prospect],"movements":[dict(asdict(x),origin=names.get(x.from_team_id),destination=names.get(x.to_team_id)) for x in rows]}
    @r.get("/api/management/financial-control")
    def control(region:str="",year:int|None=None,status:str="",offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=100)):
        with get_session(engine) as s:
            from sqlalchemy import func
            q=s.query(FinancialControl,Club.name,Country.code).join(Club,Club.id==FinancialControl.club_id).join(Country,Country.id==Club.country_id)
            if year is None:
                latest=s.query(FinancialControl.club_id,func.max(FinancialControl.year).label("year")).group_by(FinancialControl.club_id).subquery()
                q=q.join(latest,(latest.c.club_id==FinancialControl.club_id)&(latest.c.year==FinancialControl.year))
            else:q=q.filter(FinancialControl.year==year)
            if region:q=q.filter(Country.code==region)
            counts={k:v for k,v in q.with_entities(FinancialControl.status,func.count(FinancialControl.id)).group_by(FinancialControl.status)}
            if status:q=q.filter(FinancialControl.status==status)
            total=q.count()
            rows=q.order_by(FinancialControl.arrears.desc(),FinancialControl.bank_debt.desc(),FinancialControl.club_id).offset(offset).limit(limit).all()
            return {"total":total,"counts":counts,"rows":[dict({c.name:getattr(x,c.name) for c in x.__table__.columns if c.name!="id"},club=name,region=code) for x,name,code in rows]}
    @r.get("/api/management/market")
    def market(region:str="",gender:str="M",year:int=2026,offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=100)):
        with get_session(engine) as s:
            query=s.query(PlayerMovement,Team.name,Country.code).join(Team,Team.id==PlayerMovement.to_team_id).join(Country).filter(PlayerMovement.kind.in_(["transfer","international_transfer","free_transfer","loan","loan_return"]),PlayerMovement.year==year,Team.gender==gender)
            if region:query=query.filter(Country.code==region)
            n=query.count();rows=query.order_by(PlayerMovement.fee.desc(),PlayerMovement.id).offset(offset).limit(limit).all()
            names={t.id:t.name for t in s.query(Team).filter(Team.id.in_({x[0].from_team_id for x in rows}))}
            return {"total":n,"transfers":[{"id":m.player_id,"player":m.name,"origin":names.get(m.from_team_id),"destination":t,"region":c,"fee":m.fee,"kind":m.kind} for m,t,c in rows]}
    @r.get("/api/management/free-agents")
    def agents(region:str="",gender:str="M",q:str="",offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=100)):
        with get_session(engine) as s:
            query=s.query(FreeAgent,Player).join(Player).filter(FreeAgent.gender==gender,FreeAgent.status=="available",Player.team_id.is_(None))
            if region:query=query.filter(FreeAgent.region==region)
            if q:query=query.filter(or_(Player.first_name.ilike("%"+q+"%"),Player.last_name.ilike("%"+q+"%")))
            total=query.count()
            return {"total":total,"agents":[{"id":p.id,"name":p.full_name,"position":p.position,"nationality":p.nationality,"overall":p.overall,"region":a.region,"available_year":a.available_year,"birth_year":p.birth_date.year if p.birth_date else None} for a,p in query.order_by(Player.overall.desc(),Player.id).offset(offset).limit(limit)]}
    @r.get("/api/management/player/{pid}")
    def player(pid:int):
        with get_session(engine) as s:
            p=s.get(Player,pid)
            if not p:raise HTTPException(404,"Jugador inexistente")
            cs=s.query(PlayerContract).filter_by(player_id=pid).order_by(PlayerContract.start_year,PlayerContract.id).all()
            ms=s.query(PlayerMovement).filter_by(player_id=pid).order_by(PlayerMovement.year,PlayerMovement.id).all()
            ids={c.team_id for c in cs}|{i for m in ms for i in (m.from_team_id,m.to_team_id) if i}
            names={t.id:t.name for t in s.query(Team).filter(Team.id.in_(ids))}
            loans=s.query(PlayerLoan).filter_by(player_id=pid).order_by(PlayerLoan.start_year).all()
            return {"loans":[{"start":l.start_year,"end":l.end_year,"lender":names.get(l.lender_id),"borrower":names.get(l.borrower_id),"salary":l.annual_wage,"share":l.borrower_wage,"status":l.status} for l in loans],"id":p.id,"name":p.full_name,"nationality":p.nationality,"position":p.position,"overall":p.overall,"team":p.team.name if p.team else None,"active":p.is_active,"birth_year":p.birth_date.year if p.birth_date else None,
              "contracts":[{"club":names.get(c.team_id),"start":c.start_year,"end":c.end_year,"salary":c.annual_wage,"status":c.status,"ended":c.ended_year} for c in cs],
              "movements":[{"year":m.year,"kind":m.kind,"origin":names.get(m.from_team_id),"destination":names.get(m.to_team_id),"fee":m.fee} for m in ms]}
    @r.get("/api/management/international-window")
    def status(year:int=Query(2025,ge=1900,le=9997),gender:str=Query("M",pattern="^[MF]$")):
        with get_session(engine) as s:return window_status(s,year,gender)
    @r.post("/api/management/international-window")
    def execute(year:int=Query(2025,ge=1900,le=9997),gender:str=Query("M",pattern="^[MF]$")):
        if not REGIONAL_WRITE_LOCK.acquire(blocking=False):raise HTTPException(409,"Hay otra operación en curso")
        try:
            with get_session(engine) as s:
                result=run_window(s,year,gender)
                if result["state"]!="completed":raise HTTPException(409,result.get("reason","Ventana no disponible"))
                s.commit();return result
        finally:REGIONAL_WRITE_LOCK.release()
    return r
