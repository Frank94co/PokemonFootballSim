"""Annual fictional credit, ownership and federation licensing.
Cash accounting only: unpaid interest stays a liability, never a cash expense
until paid. Bank debt is not revenue; principal repayment is not an expense.
"""
from sqlalchemy import func
from models import BankLoan, BankPayment, OwnershipChange, FinancialControl, Team

def revenue(a):
    return sum(getattr(a,k) or 0 for k in ('gate','tv','sponsors','prizes','commercial_income','international_income'))

def result(a):
    return revenue(a)-sum(getattr(a,k) or 0 for k in ('wages','operations','academy_cost','facility_cost','travel_cost','debt_interest','bank_interest'))

def fund(a,f,field,amount):
    setattr(a,field,(getattr(a,field) or 0)+amount)
    delta=-amount if field in ('bank_principal','bank_interest') else amount
    a.closing+=delta
    f.balance+=delta

def amounts_due(loan,year):
    if loan.status!="active" or year<=loan.start_year:return 0,0
    # Remaining instalments follow original straight-line amortization.
    term=loan.maturity_year-loan.start_year
    scheduled=(loan.principal+term-1)//term
    principal_due=min(loan.outstanding,scheduled+loan.principal_arrears) if year<loan.maturity_year else loan.outstanding
    interest_due=loan.interest_arrears+(loan.outstanding*loan.rate_bps+9999)//10000
    return principal_due,interest_due

def due_reserves(s,ids,year):
    return {l.team_id:sum(amounts_due(l,year)) for l in s.query(BankLoan).filter(BankLoan.team_id.in_(ids),BankLoan.status=="active")}

def service(s,loan,year,a,f):
    if loan.status!="active" or year<=loan.start_year:return
    principal_due,interest_due=amounts_due(loan,year)
    available=max(0,f.balance)
    interest_paid=min(available,interest_due)
    principal_paid=min(max(0,available-interest_paid),principal_due)
    fund(a,f,'bank_interest',interest_paid)
    fund(a,f,'bank_principal',principal_paid)
    loan.outstanding-=principal_paid
    loan.principal_arrears=principal_due-principal_paid
    loan.interest_arrears=interest_due-interest_paid
    if loan.outstanding==0 and loan.interest_arrears==0:loan.status='repaid'
    s.add(BankPayment(loan_id=loan.id,year=year,principal_due=principal_due,interest_due=interest_due,
                      principal_paid=principal_paid,interest_paid=interest_paid,outstanding=loan.outstanding,
                      arrears=loan.principal_arrears+loan.interest_arrears))

def debt_totals(loans):
    return (sum(l.outstanding+l.interest_arrears for l in loans),
            sum(l.principal_arrears+l.interest_arrears for l in loans))

def load_context(s,club_ids,team_ids,year):
    loans={l.team_id:l for l in s.query(BankLoan).filter(BankLoan.team_id.in_(team_ids),BankLoan.status=='active')}
    last={r.club_id:r for r in s.query(FinancialControl).filter(FinancialControl.club_id.in_(club_ids),FinancialControl.year==year-1)}
    changes=dict(s.query(OwnershipChange.club_id,func.max(OwnershipChange.year)).filter(OwnershipChange.club_id.in_(club_ids)).group_by(OwnershipChange.club_id))
    return loans,last,changes

def finance_club(s,club,state,year,participating,sections,accounts,funds,baseline,reference,loans,previous,last_change):
    # Pay bank service first from available section cash, after ordinary owner support.
    for t in participating:
        if t.id in loans:service(s,loans[t.id],year,accounts[t.id],funds[t.id])
    def balances():
        return sum(funds[t.id].balance for t in participating)+sum(min(0,funds[t.id].balance) for t in sections if t not in participating and t.id in funds)
    club_loans=[loans[t.id] for t in sections if t.id in loans]
    bank,arrears=debt_totals(club_loans)
    cash=balances()
    extra=0
    # Only privately owned clubs can be acquired automatically. Associations
    # retain their constitution; debt is retained by the same club and sections.
    if (state.owner_type in ('private','magnate') and state.owner_reserve<baseline//20
        and state.deficit_years>=1 and cash<0 and -cash+bank<=baseline*2
        and (last_change is None or year-last_change>=5)):
        old,old_type=state.owner_name,state.owner_type
        state.owner_type='private'
        state.owner_name=f'Grupo inversor de {club.city or club.name} ({year+1})'[:150]
        initial=baseline*2
        state.owner_reserve=initial
        for t in sorted(participating,key=lambda t:funds[t.id].balance):
            amount=min(max(0,-funds[t.id].balance),max(0,baseline//2-extra),state.owner_reserve)
            fund(accounts[t.id],funds[t.id],'owner_funding',amount)
            state.owner_reserve-=amount;extra+=amount
        s.add(OwnershipChange(club_id=club.id,year=year,previous_owner=old,previous_type=old_type,
                new_owner=state.owner_name,new_type=state.owner_type,new_reserve=initial,funding=extra,
                reason='Capital agotado y dificultades recurrentes'))
    # Modest credit for a viable temporary cash shortfall, not endless rescue.
    # No loan for filiales, existing arrears, administration or repeated deficit.
    if not arrears and state.status not in ('administration','liquidated') and state.deficit_years==0 and (previous is None or previous.status!='embargo'):
        for t in sorted(participating,key=lambda t:t.id):
            a,f=accounts[t.id],funds[t.id]
            base=reference[t.id]
            # Working-capital bridge: the current year's receipts must
            # cover ordinary costs sufficiently. A narrow positive balance
            # after a documented operating/capital shock is also eligible.
            target=base//12
            shock=(a.capital_expenditure or 0)>base//10 or (a.opening or 0)>f.balance+base//10
            if (t.parent_team_id or not t.is_active or t.id in loans or f.balance>=target or
                (f.balance>=0 and not shock) or -f.balance>base//3 or bank>=baseline//2 or
                revenue(a)<base//2 or result(a)<-base//8):continue
            amount=min(target-f.balance,base//3,baseline//2-bank)
            if amount<=0 or amount<max(0,-f.balance):continue
            l=BankLoan(team_id=t.id,start_year=year,maturity_year=year+3,principal=amount,
                       outstanding=amount,rate_bps=700,interest_arrears=0,principal_arrears=0,status='active')
            s.add(l);loans[t.id]=l;club_loans.append(l);bank+=amount
            fund(a,f,'bank_draw',amount)
    cash=balances()
    bank,arrears=debt_totals(club_loans)
    rev=sum(revenue(accounts[t.id]) for t in participating)
    op=sum(result(accounts[t.id]) for t in participating)
    wage=sum(accounts[t.id].wages or 0 for t in participating)
    ratio=round(wage/max(1,rev)*100,1)
    # Ignore incomplete/test or newly admitted zero-income accounts for ratio.
    excessive=rev>0 and ratio>85
    deficit=rev>0 and op<-baseline//5
    prior_warning=previous is not None and previous.status in ('warning','embargo')
    reasons=[]
    if excessive:reasons.append('Masa salarial > 85% de ingresos')
    if deficit:reasons.append('Pérdida operativa > 20% del presupuesto de referencia')
    if cash<0:reasons.append('Tesorería consolidada negativa')
    if arrears:reasons.append('Cuotas bancarias impagadas')
    if bank>baseline:reasons.append('Deuda bancaria > presupuesto de referencia')
    strict=bool(arrears or (prior_warning and (excessive or deficit or cash<0)) or bank>baseline)
    control=FinancialControl(club_id=club.id,year=year,revenue=rev,operating_result=op,wages=wage,
                             wage_ratio=ratio,cash=cash,bank_debt=bank,arrears=arrears,
                             status='embargo' if strict else 'warning' if reasons else 'clear',
                             reason='; '.join(reasons) or 'Sin incumplimientos')
    s.add(control)
    return cash,bank,arrears,extra,control

def embargoed_teams(s):
    # Latest completed review determines the current registration restriction.
    latest=s.query(FinancialControl.club_id,func.max(FinancialControl.year).label('year')).group_by(FinancialControl.club_id).subquery()
    return {tid for tid, in s.query(Team.id).join(FinancialControl,Team.club_id==FinancialControl.club_id)
        .join(latest,(latest.c.club_id==FinancialControl.club_id)&(latest.c.year==FinancialControl.year))
        .filter(FinancialControl.status=='embargo')}
