"""Fictional club planning. Budgets are spending limits, not cash movements."""

def clamp(x,lo,hi):return max(lo,min(hi,x))

def make_plan(account, next_base, old_base, balance, debt_due, blocked=False):
    # Only recurring receipts count. No prizes, transfer sales, loans or donations.
    recurring=sum(getattr(account,k) or 0 for k in ("gate","tv","sponsors","commercial_income"))
    # Gate demand persists across promotion/relegation; TV and commercial
    # contracts are partly adjusted towards the next division.
    ratio=next_base/max(1,old_base)
    projected=int(clamp(.65*recurring*clamp(ratio**.55,.45,2.0)+.35*next_base,
                        .45*next_base,2.1*next_base))
    reserve=max(int(.35*projected),int(.35*next_base))
    available=max(0,balance-reserve-debt_due)
    # Keep recurring payroll sustainable; only a small, bounded cash supplement.
    nonpay=sum(getattr(account,k) or 0 for k in ("operations","academy_cost","facility_cost","travel_cost"))
    forecast=int(.55*nonpay*clamp(ratio,.40,2.5)+.45*next_base*.37)
    payroll=max(int(projected*.30),min(int(projected*.68),projected-forecast-int(projected*.06)))
    if not blocked:payroll+=min(int(projected*.08),available//12)
    if blocked:payroll=min(payroll,int(projected*.48))
    transfer=0 if blocked else min(available,int(next_base*.40+available*.12),int(projected*.65))
    return dict(expected_revenue=projected,payroll_limit=payroll,transfer_limit=transfer,cash_reserve=reserve)

def salary_quote(p,year,plan,roster,book,reference):
    if plan is None:return reference
    quality=clamp((p.overall or 50)/65,.45,1.5)
    starter=1.12 if p.is_titular else .88
    age=year-p.birth_date.year if p.birth_date else 25
    age_factor=.88 if age<21 else .94 if age>=32 else 1.0
    target=int(plan.payroll_limit/max(25,len(roster))*quality*starter*age_factor)
    # A weak budget does not retroactively cut committed salaries. New terms
    # have a category floor; excess commitments restrict external recruitment.
    floor=max(120,int(reference*.55))
    return max(floor,min(target,int(reference*2.6)))

def commitments(roster,book,year,exclude=None):
    return sum(c.annual_wage for p in roster if p is not exclude
               and (c:=book.current.get(p.id)) is not None and c.end_year>year)

def can_recruit(p,weak,year,plan,roster,book,reference):
    if plan is None:return True
    # Incoming player may not raise an already excessive payroll.
    old=book.current.get(weak.id)
    old_wage=old.annual_wage if old and old.end_year>year else 0
    current=commitments(roster,book,year)
    quote=salary_quote(p,year,plan,roster,book,reference)
    return current-old_wage+quote<=max(plan.payroll_limit,current)

def available_transfer(plan,account,balance,debt_due,base):
    if plan is None:return max(0,min(balance-debt_due-int(base*.15),int(base*.30)))
    return max(0,min(balance-debt_due-plan.cash_reserve,plan.transfer_limit-(account.transfers_out or 0)))

def transfer_price(player,year,seller_base,raw_value):
    # Lower tier footballers should not share a global price floor that
    # consumes the entire annual budget of an amateur club.
    return max(250,int(min(raw_value * clamp((seller_base/1500000)**.35,.16,1.15),seller_base*.22)))
