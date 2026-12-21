import unittest
from datetime import datetime
from models import *
from seed_johto import make_players
from player_contracts import ContractBook,recover_legacy_agents
from club_management import wage
from interregional_market import window_status,run_window

class ContractMarket(unittest.TestCase):
    def setUp(self):
        self.e=get_engine("sqlite://");init_db(self.e);self.s=get_session(self.e)
        s=self.s;self.teams={}
        for region,name in [("KNT","Kanto"),("GAL","Galar")]:
            country=Country(code=region,name=name);s.add(country)
            comp=Competition(country=country,name="Test "+region,type=CompetitionType.LEAGUE,division=1,gender="M");s.add(comp)
            old=Season(competition=comp,name="2025",is_finished=True);new=Season(competition=comp,name="2026");s.add_all([old,new])
            t=Team(country=country,name="Test "+region,gender="M",attack=60,defense=60,is_active=True);s.add(t);s.flush()
            s.add_all([TeamSeason(team=t,season=old),TeamSeason(team=t,season=new)])
            ps=make_players(t,1);s.add_all(ps);s.flush()
            for p in ps:
                p.birth_date=datetime(2004,1,1);p.overall=75 if region=="GAL" else 35
            s.add(TeamFinance(team_id=t.id,balance=2000000))
            s.add(SeasonAccount(team_id=t.id,year=2025,division=1,opening=2000000,closing=2000000))
            s.add(MarketCycle(region=region,gender="M",year=2025))
            self.teams[region]=t
        s.flush()
        self.book=ContractBook(s,[t.id for t in self.teams.values()])
        for r,t in self.teams.items():
            for p in t.players:self.book.sign(p,t,2026,wage(p,2026,1,r,"M"),duration=3)
        s.commit()
    def tearDown(self):self.s.close();self.e.dispose()

    def test_paid_international_and_conservation(self):
        s=self.s;a,b=self.teams["KNT"],self.teams["GAL"]
        initial={p.id for p in b.players};old_names={p.id:p.nationality for p in b.players}
        self.assertEqual(window_status(s,2025,"M")["state"],"ready")
        result=run_window(s,2025,"M");s.commit()
        self.assertEqual(result["transfers"],1)
        m=s.query(PlayerMovement).filter_by(kind="international_transfer").one()
        self.assertIn(m.player_id,initial)
        self.assertEqual(m.from_team_id,b.id);self.assertEqual(m.to_team_id,a.id)
        p=s.get(Player,m.player_id);self.assertEqual(p.nationality,old_names[p.id]);self.assertEqual(p.team_id,a.id)
        self.assertEqual(sum(x.transfers_in for x in s.query(SeasonAccount)),sum(x.transfers_out for x in s.query(SeasonAccount)))
        for t in (a,b):
            self.assertEqual(len([p for p in t.players if p.is_active]),25)
            self.assertEqual(len({p.dorsal for p in t.players if p.is_active}),25)
            ledger=s.query(SeasonAccount).filter_by(team_id=t.id).one()
            self.assertEqual(ledger.closing,ledger.opening+ledger.transfers_in-ledger.transfers_out-ledger.operations)
            self.assertEqual(ledger.closing,s.get(TeamFinance,t.id).balance)
        c=s.query(PlayerContract).filter_by(player_id=p.id,status="active").one()
        self.assertEqual(c.team_id,a.id);self.assertEqual(c.start_year,2026)
        self.assertEqual(s.query(PlayerContract).filter_by(player_id=p.id,status="transferred").count(),1)
        count=s.query(PlayerMovement).count();self.assertEqual(run_window(s,2025,"M"),result);self.assertEqual(s.query(PlayerMovement).count(),count)

    def test_agent_can_sign_without_fee(self):
        s=self.s;b=self.teams["GAL"];a=self.teams["KNT"];weak=next(p for p in a.players if not p.is_titular)
        p=next(p for p in b.players if not p.is_titular and p.position==weak.position)
        original=p.id
        self.book.release(p,b,2026,"expired");s.commit()
        self.assertIsNone(p.team_id);self.assertFalse(p.is_active)
        res=run_window(s,2025,"M");s.commit()
        self.assertEqual(res["free_signings"],1)
        self.assertEqual(s.get(Player,original).team_id,a.id)
        self.assertEqual(s.get(FreeAgent,original).status,"signed")
        self.assertEqual(s.query(PlayerMovement).filter_by(player_id=original,kind="free_transfer").one().fee,0)
        self.assertEqual(s.query(PlayerContract).filter_by(player_id=original,status="active").count(),1)

    def test_recover_only_recorded_old_releases(self):
        s=self.s;t=self.teams["KNT"];p=t.players[0];q=t.players[1]
        self.book.end(p,2025,"terminated");self.book.end(q,2025,"retired")
        p.is_active=False;q.is_active=False
        s.add_all([PlayerMovement(player_id=p.id,name=p.full_name,kind="released",year=2025,from_team_id=t.id),PlayerMovement(player_id=q.id,name=q.full_name,kind="retired",year=2025,from_team_id=t.id)])
        s.flush();recover_legacy_agents(s,"KNT","M",2026)
        self.assertIsNone(p.team_id);self.assertEqual(s.get(FreeAgent,p.id).status,"available")
        self.assertIsNone(s.get(FreeAgent,q.id))
        recover_legacy_agents(s,"KNT","M",2026);self.assertEqual(s.query(FreeAgent).count(),1)

    def test_markets_wait_and_do_not_rewrite(self):
        s=self.s;marker=s.query(MarketCycle).filter_by(region="GAL").one();s.delete(marker);s.flush()
        self.assertEqual(run_window(s,2025,"M")["state"],"waiting")
        s.add(MarketCycle(region="GAL",gender="M",year=2025));s.flush()
        t=self.teams["KNT"];new=s.query(Season).join(Competition).filter(Competition.country_id==t.country_id,Season.name=="2026").one()
        other=Team(country=t.country,name="Opponent",gender="M");s.add(other);s.flush()
        s.add(Match(season=new,home_team=t,away_team=other,status=MatchStatus.FINISHED,home_score=1,away_score=0));s.flush()
        self.assertEqual(run_window(s,2025,"M")["state"],"unavailable")
        self.assertEqual(s.query(InternationalMarketCycle).count(),0)
if __name__=="__main__":unittest.main()
