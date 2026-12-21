"""Each team plays at most once per matchday and every opponent equally."""
import unittest
from collections import Counter
from datetime import datetime
from models import Team,Season
from season_manager import _round_robin
from seed_johto import round_robin_fixture
from seed_femenino import round_robin_4legs
class CalendarTests(unittest.TestCase):
 def check_calendar(self,generate,n,legs):
    teams=[Team(name=str(i)) for i in range(n)]
    fixtures=generate(teams,Season(name="2025"),datetime(2025,3,1))
    self.assertEqual(len(fixtures),n*(n-1)*legs//2)
    pairs=Counter((m.home_team.name,m.away_team.name) for m in fixtures)
    self.assertEqual(len(pairs),n*(n-1))
    self.assertTrue(all(v==legs//2 for v in pairs.values()))
    by_day=Counter((t.name,m.matchday) for m in fixtures for t in (m.home_team,m.away_team))
    self.assertTrue(all(v==1 for v in by_day.values()))
 def test_shared_even_odd(self):
    for n in (2,3,5,6,8,12,13,14,18,20):
        for legs in (2,4):
            with self.subTest(n=n,legs=legs):self.check_calendar(lambda t,s,d:_round_robin(t,s,d,"test",legs),n,legs)
 def test_johto_male(self):
    for n in (8,12,16):
        self.check_calendar(lambda t,s,d:round_robin_fixture(t,s,d,2),n,2)
 def test_johto_female(self):
    self.check_calendar(round_robin_4legs,8,4)
if __name__=="__main__":unittest.main()
