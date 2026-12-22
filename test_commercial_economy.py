"""Financial statements, attendance, fixed sponsorships and FIFP receipts."""
import json,unittest
from datetime import datetime
from models import *
from club_management import process_offseason,tier,wage
from seed_johto import make_players
from match_center import detail
from management_api import router_management

class CommercialTest(unittest.TestCase):
    def setUp(self):
        self.engine=get_engine("sqlite://");init_db(self.engine);self.s=get_session(self.engine);s=self.s
        c=Country(name="Kanto",code="KNT");s.add(c);s.flush()
        self.teams=[]
        for n,size,level in (("Gran club","G",87),("Club local","S",55)):
            club=Club(country_id=c.id,name=n,city="Celeste");s.add(club)
            t=Team(country=c,club=club,name=n,gender="M",city="Celeste",size=size,attack=level,defense=level)
            s.add(t);s.flush();self.teams.append(t)
            ps=make_players(t,1);s.add_all(ps);s.flush()
            for p in ps:p.birth_date=datetime(2005,1,1)
            s.add(TeamFinance(team_id=t.id,balance=9000000))
        league=Competition(country=c,name="Liga",type=CompetitionType.LEAGUE,division=1,gender="M")
        cup=Competition(country=c,name="Copa",type=CompetitionType.CUP,division=1,gender="M")
        s.add_all([league,cup]);s.flush();self.matches={}
        a,b=self.teams
        for y in (2025,2026,2027):
            ls=Season(competition=league,name=str(y));cs=Season(competition=cup,name=str(y));s.add_all([ls,cs]);s.flush()
            for t in self.teams:s.add(TeamSeason(team=t,season=ls))
            status=MatchStatus.FINISHED if y==2025 else MatchStatus.SCHEDULED
            for home,away in ((a,b),(b,a)):
                m=Match(season=ls,home_team=home,away_team=away,status=status,home_score=2 if y==2025 else None,away_score=0 if y==2025 else None,matchday=1)
                s.add(m);s.flush();self.matches[y,home.id]=m
            if y==2025:
                self.final=Match(season=cs,home_team=a,away_team=b,status=status,home_score=1,away_score=0,round=MatchRound.FINAL,notes="|neutral|")
                s.add(self.final)
                for t in self.teams:s.add(Standing(season=ls,team=t,played=2,points=3))
        s.commit()
    def tearDown(self):self.s.close();self.engine.dispose()
    def edition(self,y):
        s=self.s;a,b=self.teams
        data={"tournaments":{"CL":{"entrants":[{"id":a.id,"region":"KNT"},{"id":b.id,"region":"KNT"}],
            "matches":[{"home":a.id,"away":b.id,"home_score":2,"away_score":0}],"champion":a.id,"runner_up":b.id}}}
        e=FifpEdition(kind="clubs",gender="M",year=y,payload=json.dumps(data));s.add(e);s.flush();return e
    def test_gate_sponsorship_reputation_and_international(self):
        s=self.s;a,b=self.teams
        prior=self.edition(2025);ed=self.edition(2026)
        self.assertTrue(process_offseason(s,"KNT","M",2025));s.flush()
        self.assertEqual(s.query(MatchReceipt).count(),3)
        self.assertEqual(s.query(FifpClubSettlement).count(),2)
        self.assertEqual({x.edition_id for x in s.query(FifpClubSettlement)},{ed.id}) # no historic windfall
        self.assertGreater(s.get(CommercialProfile,a.id).capacity,s.get(CommercialProfile,b.id).capacity)
        gross=0; receipts=list(s.query(MatchReceipt))
        for r in receipts:
            self.assertLessEqual(r.attendance,r.capacity)
            self.assertEqual(r.gross,r.attendance*r.ticket_price)
            self.assertEqual(r.gross,r.home_share+r.away_share);gross+=r.gross
        final=s.get(MatchReceipt,self.final.id)
        self.assertTrue(final.neutral);self.assertLessEqual(abs(final.home_share-final.away_share),1)
        self.assertEqual(detail(self.final,s)["attendance"],final.attendance)
        accounts=s.query(SeasonAccount).filter_by(year=2025).all()
        self.assertEqual(sum(x.gate for x in accounts),gross)
        for x in accounts:
            self.assertEqual(x.closing,x.opening+x.gate+x.tv+x.sponsors+x.prizes+x.transfers_in+x.owner_funding+x.commercial_income+x.international_income-x.operations-x.wages-x.academy_cost-x.transfers_out-x.debt_interest-x.travel_cost-x.facility_cost-x.capital_expenditure+x.bank_draw-x.bank_principal-x.bank_interest)
            self.assertEqual(x.closing,s.get(TeamFinance,x.team_id).balance)
        self.assertGreater(accounts[0].international_income,0)
        fixed={x.team_id:x.annual_fee for x in s.query(Sponsorship)}
        self.assertFalse(process_offseason(s,"KNT","M",2025))
        # Finish next course; sponsor is still in term, old FIFP settlement never repeated.
        for home in (a,b):
            m=self.matches[2026,home.id];m.status=MatchStatus.FINISHED;m.home_score=0;m.away_score=0
        s.flush()
        self.assertTrue(process_offseason(s,"KNT","M",2026));s.flush()
        self.assertEqual(s.query(FifpClubSettlement).count(),2)
        self.assertEqual(s.query(MatchReceipt).count(),5)
        self.assertEqual(s.query(Sponsorship).count(),2)
        for x in s.query(CommercialSeason).filter_by(year=2026):
            ledger=s.query(SeasonAccount).filter_by(team_id=x.team_id,year=2026).one()
            self.assertEqual(ledger.sponsors,fixed[x.team_id]+x.sponsor_bonus)
            self.assertEqual(ledger.international_income,0)
        self.assertEqual(self.final.home_score,1)
        getter=next(r.endpoint for r in router_management(self.engine).routes if r.path=="/api/management/team/{tid}")
        self.assertEqual(len(getter(a.id)["commercial"]["seasons"]),2)
    def test_amateur_reference_wages(self):
        a=self.teams[0];p=a.players[0]
        self.assertLess(wage(p,2025,10,"GAL","M")*25,tier("GAL","M",10))
if __name__=="__main__":unittest.main()
