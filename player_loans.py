"""Domestic full-season loans. The registration moves; the employment contract does not."""
from collections import defaultdict
from models import PlayerLoan,Player,PlayerMovement,Team
from player_contracts import record,get_age

def return_loans(s,ids,year):
    adjustments=defaultdict(int)
    for loan in s.query(PlayerLoan).filter(PlayerLoan.lender_id.in_(ids),PlayerLoan.status=="active",PlayerLoan.end_year<=year+1):
        p=s.get(Player,loan.player_id)
        if p.team_id!=loan.borrower_id or not p.is_active:
            raise ValueError("Cesión inconsistente: no se puede cerrar el curso.")
        if loan.start_year==year:
            adjustments[loan.lender_id]-=loan.borrower_wage
            adjustments[loan.borrower_id]+=loan.borrower_wage
        owner=s.get(Team,loan.lender_id)
        used={x.dorsal for x in owner.players if x.is_active}
        borrower=s.get(Team,loan.borrower_id)
        for t,delta in ((owner,loan.lender_delta),(borrower,loan.borrower_delta)):
            t.attack=max(25,min(99,t.attack-delta));t.defense=max(25,min(99,t.defense-delta))
        p.team=owner
        p.dorsal=loan.original_number if loan.original_number not in used else next(i for i in range(1,100) if i not in used)
        p.is_titular=loan.original_starter
        loan.status="returned"
        record(s,p,year+1,"loan_return",loan.borrower_id,loan.lender_id)
    s.flush()
    return adjustments

def issue_loans(s,region,gender,nxt,new,teams,rosters,finances,book,tier):
    # Max one incoming or outgoing per team; no fees and 50% wages.
    # Lower-tier recipients, no affiliates, no future contract expiration.
    candidates=defaultdict(list)
    from models import SeasonBudget
    from dynamic_budget import commitments
    plans={p.team_id:p for p in s.query(SeasonBudget).filter(SeasonBudget.team_id.in_(new),SeasonBudget.year==nxt)}
    from financial_control import due_reserves
    due=due_reserves(s,new,nxt)
    used=set()
    from institution_management import administration_teams
    blocked=administration_teams(s)
    traded={p for p, in s.query(PlayerMovement.player_id).filter(PlayerMovement.year==nxt,
         PlayerMovement.kind.in_(["transfer","international_transfer","free_transfer","loan_return","academy"]))}
    def eligible(t):
        return t.is_active and not t.parent_team_id and not (region=="PAL" and t.name.startswith("Athletic Club Hozkailu"))
    for tid,d in sorted(new.items()):
        t=teams[tid]
        if not eligible(t) or d>3 or len(rosters[tid])<25 or finances[tid].balance<0:continue
        for p in rosters[tid]:
            c=book.current.get(p.id)
            if p.id not in traded and not p.is_titular and get_age(p,nxt)<=23 and c and c.team_id==tid and c.end_year>nxt+1 and sum(x.position==p.position for x in rosters[tid])>=3:
                candidates[p.position].append((tid,p,c))
    for arr in candidates.values():arr.sort(key=lambda row:(-(row[1].overall or 0),row[0],row[1].id))
    for tid,d in sorted(new.items(),key=lambda x:(x[1],x[0])):
        t=teams[tid]
        if tid in blocked or tid in used or d<2 or not eligible(t) or len(rosters[tid])!=25 or finances[tid].balance<=0:continue
        weak_by_pos={}
        for p in rosters[tid]:
            if not p.is_titular and (p.position not in weak_by_pos or (p.overall or 0)<(weak_by_pos[p.position].overall or 0)):
                weak_by_pos[p.position]=p
        for weak in sorted(weak_by_pos.values(),key=lambda p:p.overall or 0):
            for lender,p,c in candidates[weak.position]:
                if lender in used or new[lender]>=d or teams[lender].club_id==t.club_id and t.club_id is not None:continue
                if (p.overall or 0)<(weak.overall or 0)+5:break
                share=c.annual_wage//2
                if share>min(finances[tid].balance//4,int(tier(region,gender,d)*.08)):continue
                plan=plans.get(tid)
                if plan and (finances[tid].balance-due.get(tid,0)-share<plan.cash_reserve or
                    commitments(rosters[tid],book,nxt)+share>plan.payroll_limit):continue
                used.update((lender,tid))
                source=teams[lender]
                loss=-max(0,min(.5,source.attack-25,source.defense-25))
                gain=max(0,min(3,((p.overall or 0)-(weak.overall or 0))*.08,99-t.attack,99-t.defense))
                source.attack+=loss;source.defense+=loss;t.attack+=gain;t.defense+=gain
                s.add(PlayerLoan(player_id=p.id,lender_id=lender,borrower_id=tid,start_year=nxt,end_year=nxt+1,
                                 annual_wage=c.annual_wage,borrower_wage=share,lender_delta=loss,borrower_delta=gain,original_number=p.dorsal,original_starter=p.is_titular,status="active"))
                occupied={x.dorsal for x in rosters[tid]}
                p.team=t;p.dorsal=next(i for i in range(1,100) if i not in occupied)
                p.is_titular=any(x.is_titular and x.position==p.position and (x.overall or 0)<(p.overall or 0) for x in rosters[tid])
                rosters[lender].remove(p);rosters[tid].append(p)
                record(s,p,nxt,"loan",lender,tid)
                break
            if tid in used:break
    s.flush()
