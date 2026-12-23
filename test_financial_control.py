"""Regression tests for financing, ownership, embargo and migration."""
import unittest
from models import *
from club_management import tier
from institution_management import review_institutions,administration_teams
from financial_control import debt_totals
from management_api import router_management

class FinancialTest(unittest.TestCase):
    def setUp(self):
        self.engine=get_engine("sqlite://");init_db(self.engine);self.s=get_session(self.engine)
        s=self.s;c=Country(code="KNT",name="Kanto");s.add(c);s.flush()
        club=Club(country_id=c.id,name="Club de prueba",city="Celeste");s.add(club)
        self.t=Team(country=c,club=club,name=club.name,city=club.city,gender="M");s.add(self.t)
        league=Competition(country=c,name="Primera",gender="M",division=1,type=CompetitionType.LEAGUE)
        s.add(league);s.flush()
        for y in range(2025,2032):
            season=Season(competition=league,name=str(y));s.add(season);s.add(TeamSeason(team=self.t,season=season))
        self.f=TeamFinance(team_id=self.t.id,balance=0);s.add(self.f);s.flush()
        self.base=tier("KNT","M",1)
    def tearDown(self):self.s.close();self.engine.dispose()
    def close(self,y,cash,rev=None,wages=None,opening=0):
        b=self.base;rev=b if rev is None else rev;wages=b//2 if wages is None else wages
        self.f.balance=cash
        l=SeasonAccount(team_id=self.t.id,year=y,division=1,opening=opening,closing=cash,tv=rev,wages=wages)
        self.s.add(l);self.s.flush()
        review_institutions(self.s,"KNT",y,{self.t.id});self.s.flush()
        return l,self.s.query(FinancialControl).filter_by(club_id=self.t.club_id,year=y).one()
    def test_loan_amortization_and_idempotence(self):
        s=self.s;b=self.base
        a,c=self.close(2025,-b//10)
        loan=s.query(BankLoan).one()
        self.assertEqual(loan.principal,a.bank_draw)
        self.assertGreater(a.closing,0)
        self.assertEqual(a.closing,-b//10+loan.principal)
        self.assertEqual(c.bank_debt,loan.principal)
        review_institutions(s,"KNT",2025,{self.t.id})
        self.assertEqual(s.query(BankLoan).count(),1)
        principal=loan.principal
        total=0
        for y in (2026,2027,2028):
            a,c=self.close(y,b)
            total+=a.bank_principal
            self.assertGreater(a.bank_interest,0)
            self.assertEqual(a.closing,b-a.bank_principal-a.bank_interest)
            review_institutions(s,"KNT",y,{self.t.id})
        self.assertEqual(total,principal)
        self.assertEqual(loan.status,"repaid")
        self.assertEqual(s.query(BankPayment).count(),3)
        self.assertEqual(debt_totals([loan]),(0,0))
    def test_viable_positive_cash_bridge(self):
        b=self.base
        a,c=self.close(2025,b//50,opening=b//3)
        self.assertGreater(a.bank_draw,0)
        self.assertEqual(c.bank_debt,a.bank_draw)
        self.assertGreaterEqual(a.closing,b//12)

    def test_missed_payment_embargo_and_recovery(self):
        s=self.s;b=self.base
        self.close(2025,-b//10)
        loan=s.query(BankLoan).one()
        a,c=self.close(2026,0)
        self.assertEqual(c.status,"embargo")
        self.assertGreater(c.arrears,0)
        self.assertEqual(a.bank_principal+a.bank_interest,0)
        self.assertIn(self.t.id,administration_teams(s))
        p=s.query(BankPayment).one();self.assertGreater(p.principal_due,0)
        a,c=self.close(2027,b)
        self.assertEqual(c.arrears,0);self.assertEqual(c.status,"clear")
        self.assertNotIn(self.t.id,administration_teams(s))
        self.assertGreater(a.bank_principal,p.principal_due)
    def test_expensive_wages_and_report(self):
        s=self.s;b=self.base
        a,c=self.close(2025,b,rev=b,wages=b)
        self.assertEqual(c.status,"warning")
        a,c=self.close(2026,b,rev=b,wages=b)
        self.assertEqual(c.status,"embargo")
        self.assertIn(self.t.id,administration_teams(s))
        s.commit()
        r=router_management(self.engine)
        profile=next(x.endpoint for x in r.routes if x.path=="/api/management/team/{tid}")(self.t.id)
        self.assertEqual(len(profile["institution_finance"]["controls"]),2)
        endpoint=next(x.endpoint for x in r.routes if x.path=="/api/management/financial-control")
        data=endpoint(region="KNT",year=None,status="embargo",offset=0,limit=50)
        self.assertEqual(data["counts"],{"embargo":1});self.assertEqual(data["total"],1)
    def test_takeover_keeps_identity_and_debt(self):
        s=self.s;b=self.base
        state=InstitutionFinance(club_id=self.t.club_id,owner_type="private",owner_name="Antigua propiedad",owner_reserve=0,status="debt",deficit_years=1)
        s.add(state)
        loan=BankLoan(team_id=self.t.id,start_year=2024,maturity_year=2027,principal=b//4,outstanding=b//4,rate_bps=700,status="active")
        s.add(loan);s.flush();cid=self.t.club_id
        a,c=self.close(2025,-b//5)
        event=s.query(OwnershipChange).one()
        self.assertEqual(event.previous_owner,"Antigua propiedad")
        self.assertEqual(state.owner_name,event.new_owner)
        self.assertEqual(state.owner_reserve,event.new_reserve-event.funding)
        self.assertEqual(a.owner_funding,event.funding)
        self.assertEqual(self.t.club_id,cid)
        self.assertEqual(loan.outstanding,b//4)
        self.assertGreater(c.arrears,0)
        self.assertEqual(c.status,"embargo")
    def test_association_cannot_be_sold(self):
        s=self.s;b=self.base
        s.add(InstitutionFinance(club_id=self.t.club_id,owner_type="association",owner_name="Socios",owner_reserve=0,status="debt",deficit_years=1))
        self.close(2025,-b//5)
        self.assertEqual(s.query(OwnershipChange).count(),0)
        self.assertEqual(s.query(BankLoan).count(),0)
        self.assertEqual(s.get(InstitutionFinance,self.t.club_id).status,"administration")

if __name__=="__main__":unittest.main()
