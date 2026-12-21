import unittest
from datetime import datetime
from models import *
from seed_johto import make_players
from club_management import process_offseason,membership,tier
from player_contracts import ContractBook
from institution_management import review_institutions
from management_api import router_management

class InstitutionalTest(unittest.TestCase):
    def setUp(self):
        self.e=get_engine("sqlite://");init_db(self.e);self.s=get_session(self.e);s=self.s
        self.c=Country(name="Kanto",code="KNT");s.add(self.c);self.teams=[]
        for d in (1,2):
            comp=Competition(country=self.c,name=f"Liga {d}",division=d,gender="M",type=CompetitionType.LEAGUE)
            s.add(comp)
            club=Club(country_id=1,name=f"Club {d}",city="Celeste");s.add(club)
            t=Team(country=self.c,club=club,name=club.name,gender="M",city="Celeste",attack=65,defense=65)
            s.add(t);s.flush();self.teams.append(t)
            for y in (2025,2026,2027):
                season=Season(competition=comp,name=str(y));s.add(season)
                s.add(TeamSeason(season=season,team=t,group_number=1))
            players=make_players(t,d);s.add_all(players);s.flush()
            book=ContractBook(s,[t.id])
            for p in players:
                p.birth_date=datetime(2005,1,1);p.overall=75 if d==1 else 45
                book.sign(p,t,2025,10000,duration=4)
            s.add(TeamFinance(team_id=t.id,balance=2000000))
        s.commit()
    def tearDown(self):self.s.close();self.e.dispose()
    def test_loan_lifecycle_and_payroll(self):
        s=self.s;a,b=self.teams
        self.assertTrue(process_offseason(s,"KNT","M",2025))
        loan=s.query(PlayerLoan).filter_by(status="active").one()
        self.assertEqual((loan.lender_id,loan.borrower_id),(a.id,b.id))
        pid=loan.player_id
        c=s.query(PlayerContract).filter_by(player_id=pid,status="active").one()
        self.assertEqual(c.team_id,a.id);self.assertEqual(s.get(Player,pid).team_id,b.id)
        self.assertEqual(len([p for p in a.players if p.is_active]),24)
        self.assertEqual(len([p for p in b.players if p.is_active]),26)
        expected={t.id:sum(c.annual_wage for c in s.query(PlayerContract).filter_by(team_id=t.id,status="active")) for t in (a,b)}
        expected[a.id]-=loan.borrower_wage;expected[b.id]+=loan.borrower_wage
        loanid=loan.id
        s.commit()
        # Test profile including borrowed contract and borrower wage.
        getter=next(r.endpoint for r in router_management(self.e).routes if r.path=="/api/management/team/{tid}")
        profile=getter(b.id)
        row=next(x for x in profile["players"] if x["id"]==pid)
        self.assertEqual(row["contract"]["team_id"],a.id);self.assertEqual(row["wage"],loan.borrower_wage)
        self.assertFalse(process_offseason(s,"KNT","M",2025))
        self.assertTrue(process_offseason(s,"KNT","M",2026))
        self.assertEqual(s.get(PlayerLoan,loanid).status,"returned")
        for t in (a,b):
            self.assertEqual(s.query(SeasonAccount).filter_by(year=2026,team_id=t.id).one().wages,expected[t.id])
        self.assertEqual(s.query(PlayerMovement).filter_by(player_id=pid,kind="loan_return").count(),1)
        self.assertEqual(s.query(PlayerContract).filter_by(player_id=pid,status="active").count(),1)
    def test_failed_club_refunds_and_keeps_history(self):
        s=self.s;a,b=self.teams
        # A three-year sustained debt situation, with no next-course play.
        club=b.club
        oldid=b.id;oldclub=club.id
        f=s.get(TeamFinance,oldid);f.balance=-3000000
        s.add(InstitutionFinance(club_id=oldclub,owner_type="association",owner_name="Socios",owner_reserve=0,status="administration",deficit_years=2))
        s.add(SeasonAccount(team_id=oldid,year=2026,division=2,opening=-3000000,closing=-3000000))
        s.flush()
        season=s.query(Season).join(Competition).filter(Season.name=="2026",Competition.division==2).one()
        past=Match(season=season,home_team=a,away_team=b,status=MatchStatus.FINISHED,home_score=1,away_score=2);s.add(past)
        nxt=s.query(Season).join(Competition).filter(Season.name=="2027",Competition.division==2).one()
        upcoming=Match(season=nxt,home_team=a,away_team=b,status=MatchStatus.SCHEDULED);s.add(upcoming)
        s.add(Standing(season=nxt,team=b,points=0));s.flush()
        review_institutions(s,"KNT",2026,{oldid})
        successor=s.query(Club).filter_by(predecessor_club_id=oldclub).one()
        new=successor.teams[0]
        self.assertFalse(b.is_active);self.assertFalse(club.is_active)
        self.assertEqual(past.away_team_id,oldid);self.assertEqual(past.away_score,2)
        self.assertEqual(upcoming.away_team_id,new.id)
        self.assertEqual(membership(s,"KNT","M",2027)[new.id],2)
        self.assertNotIn(oldid,membership(s,"KNT","M",2027))
        self.assertEqual(s.query(FreeAgent).filter_by(last_team_id=oldid).count(),25)
        self.assertEqual(s.query(PlayerContract).filter_by(team_id=new.id,status="active").count(),25)
        self.assertGreater(s.get(TeamFinance,new.id).balance,0);self.assertLess(f.balance,0)
        self.assertEqual(s.get(InstitutionFinance,oldclub).status,"liquidated")
        review_institutions(s,"KNT",2026,{oldid})
        self.assertEqual(s.query(Club).filter_by(predecessor_club_id=oldclub).count(),1)
    def test_owner_funds_and_accounting(self):
        s=self.s;a,b=self.teams
        a.club.name="Corona Dorada";f=s.get(TeamFinance,a.id);f.balance=-50000
        s.add(SeasonAccount(team_id=a.id,division=1,year=2025,opening=-50000,closing=-50000))
        s.flush();review_institutions(s,"KNT",2025,{a.id})
        r=s.query(InstitutionReview).filter_by(club_id=a.club_id).one()
        ledger=s.query(SeasonAccount).filter_by(team_id=a.id,year=2025).one()
        self.assertGreater(r.owner_funding,0);self.assertEqual(r.interest,2500)
        self.assertEqual(ledger.closing,ledger.opening+ledger.owner_funding-ledger.debt_interest)
        self.assertEqual(f.balance,ledger.closing)
        reserve=s.get(InstitutionFinance,a.club_id).owner_reserve
        review_institutions(s,"KNT",2025,{a.id})
        self.assertEqual(s.get(InstitutionFinance,a.club_id).owner_reserve,reserve)
    def test_shared_institution_waits_for_both_sections(self):
        s=self.s;a,b=self.teams
        # Attach an independent female section to the same institution.
        female=Team(country=self.c,club=a.club,name="Club 1 F",gender="F");s.add(female);s.flush()
        comp=Competition(country=self.c,name="Liga F",gender="F",division=1,type=CompetitionType.LEAGUE);s.add(comp)
        for y in (2025,2026):
            season=Season(competition=comp,name=str(y));s.add(season);s.add(TeamSeason(team=female,season=season))
        s.add(TeamFinance(team_id=female.id,balance=100000))
        s.add(SeasonAccount(team_id=a.id,year=2025,division=1,opening=2000000,closing=2000000))
        s.flush();review_institutions(s,"KNT",2025,{a.id})
        self.assertIsNone(s.query(InstitutionReview).filter_by(club_id=a.club_id).first())
        s.add(SeasonAccount(team_id=female.id,year=2025,division=1,opening=100000,closing=100000))
        s.flush();review_institutions(s,"KNT",2025,{female.id})
        self.assertEqual(s.query(InstitutionReview).filter_by(club_id=a.club_id).one().balance,2100000)
        review_institutions(s,"KNT",2025,{a.id,female.id})
        self.assertEqual(s.query(InstitutionReview).filter_by(club_id=a.club_id).count(),1)
if __name__=="__main__":unittest.main()
