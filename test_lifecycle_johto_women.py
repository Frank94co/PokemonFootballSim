import unittest
from datetime import datetime
from models import *
from player_contracts import ContractBook,retire_old_agents
from club_management import operating_cost
from johto_women import advance,league_seasons,admission_count
from seed_femenino import seed_femenino
from simulator import LeagueRunner
from johto_reform import ensure_split,enforce_positions
from types import SimpleNamespace

class LifecycleWomen(unittest.TestCase):
    def setUp(self):
        self.engine=get_engine("sqlite://");init_db(self.engine)
        self.s=get_session(self.engine)
        country=Country(code="JHT",name="Johto");self.s.add(country);self.s.flush()
        for i in range(8):
            c=Club(name=f"Club {i}",country_id=country.id,city="Malva",is_active=True)
            t=Team(name=c.name,country=country,club=c,city=c.city,gender="M",is_active=True)
            self.s.add_all([c,t]);self.s.flush();self.s.add(TeamFinance(team_id=t.id,balance=4000000))
        self.s.commit()
    def tearDown(self):self.s.close();self.engine.dispose()
    def test_old_free_agents_retire_and_history_remains(self):
        s=self.s;t=s.query(Team).first()
        p=Player(first_name="Ken",last_name="Abe",team=t,birth_date=datetime(2005,1,1),overall=50)
        s.add(p);s.flush();pid=p.id
        book=ContractBook(s,[t.id]);book.sign(p,t,2025,100);book.release(p,t,2025,"released");s.flush()
        retire_old_agents(s,"M",2031,"JHT");s.flush()
        self.assertEqual(s.get(FreeAgent,pid).status,"retired")
        self.assertEqual(s.get(Player,pid).full_name,"Ken Abe")
        self.assertEqual(s.query(PlayerMovement).filter_by(kind="free_agent_exit").count(),1)
        retire_old_agents(s,"M",2031,"JHT");s.flush()
        self.assertEqual(s.query(PlayerMovement).filter_by(kind="free_agent_exit").count(),1)
    def finish(self,year):
        # Actual match engine, including split and cup, no synthetic tables.
        import api
        s=self.s
        for season in league_seasons(s,year).values():LeagueRunner(s).simulate_season(season.id,False)
        api._do_simulate_copa(s,LeagueRunner(s),year,"F")
    def test_expansion_and_cup_split(self):
        s=self.s;seed_femenino(2025,engine=self.engine);s.expire_all()
        self.finish(2025);advance(s,2026);s.commit()
        self.finish(2026);r=advance(s,2027);s.commit()
        self.assertEqual(r["new_teams"],2)
        self.assertEqual(len(league_seasons(s,2027)[1].team_seasons),10)
        self.assertEqual(s.query(Team).filter(Team.gender=="F",Team.founded==2027).count(),2)
        created=s.query(Team).filter(Team.gender=="F",Team.founded==2027).all()
        self.assertEqual(sum(any(other.gender=="M" for other in t.club.teams) for t in created),1)
        self.assertTrue(all(t.parent_team_id is None for t in created))
        self.finish(2027)
        comp=s.query(Competition).filter_by(gender="F",type=CompetitionType.CUP).one()
        cup=s.query(Season).filter_by(competition_id=comp.id,name="2027").one()
        self.assertEqual(len(cup.matches),9);self.assertTrue(cup.is_finished)
        from simulation_metrics import snapshot
        self.assertEqual(snapshot(s,2027)["checks"]["pending_league_matches"],0)
        advance(s,2028);s.commit();self.finish(2028);advance(s,2029);s.commit()
        first=league_seasons(s,2029)[1]
        self.assertEqual(len(first.team_seasons),12)
        self.finish(2029)
        self.assertEqual(len(first.matches),228)
        self.assertTrue(all(st.played==38 for st in first.standings))
        self.assertEqual(sum(ts.side=="A" for ts in first.team_seasons),6)
        self.assertEqual(sum(ts.side=="B" for ts in first.team_seasons),6)
        # Create the next tier on the same tested timeline without waiting
        # four full seasons: move the two most recent foundings back for fixture setup.
        for t in s.query(Team).filter_by(gender="F"):
            if t.founded and t.founded>=2027:t.founded=2025
        s.commit();r=advance(s,2030);s.commit()
        self.assertEqual(r["new_teams"],8)
        self.assertEqual({d:len(x.team_seasons) for d,x in league_seasons(s,2030).items()},{1:12,2:8})
        self.finish(2030);advance(s,2031);s.commit()
        self.assertEqual(sum(ts.is_promoted for ts in league_seasons(s,2030)[2].team_seasons),2)
        self.assertEqual(sum(ts.is_relegated for ts in league_seasons(s,2030)[1].team_seasons),2)
        self.assertEqual(snapshot(s,2030)["checks"]["account_mismatches"],0)
        self.assertEqual(len(league_seasons(s,2025)[1].team_seasons),8)
    def test_recovery_and_thresholds(self):
        p=SimpleNamespace(training_level=4,academy_level=4)
        self.assertLess(operating_cost(100000,6,p,"JHT","M",2025,1,True)[0],
                        operating_cost(100000,6,p,"JHT","M",2025,1)[0])
        self.assertEqual([admission_count(8,1),admission_count(8,2),admission_count(12,3),admission_count(12,4)],[0,2,0,8])
if __name__=="__main__":unittest.main()
