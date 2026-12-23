import unittest
from collections import Counter
from models import *
from alola import seed_alola,simulate_alola,close_alola
from club_management import process_offseason
from fifp_details import archive_details
from fifp_engine import match
from datetime import date
import random

class ManagementTest(unittest.TestCase):
    def setUp(self):
        self.e=get_engine("sqlite://")
        init_db(self.e)
        self.s=get_session(self.e)
        seed_alola(self.s,2025)
    def tearDown(self):
        self.s.close();self.e.dispose()

    def test_finance_youth_market_and_idempotency(self):
        s=self.s
        simulate_alola(s,2025)
        ids=[t.id for t in s.query(Team).filter_by(gender="M").order_by(Team.id)]
        a,b=[s.get(Team,i) for i in ids[:2]]
        weak=next(p for p in a.players if not p.is_titular)
        for p in a.players:
            if not p.is_titular:p.overall=35
        weak.overall=25;weak.birth_date=datetime(1998,1,1)
        strong=next(p for p in b.players if not p.is_titular and p.position==weak.position)
        strong.overall=80;strong.birth_date=datetime(2004,1,1)
        before={m.id:(m.home_score,m.away_score) for m in s.query(Match).filter_by(status=MatchStatus.FINISHED)}
        close_alola(s,2025)
        self.assertEqual(s.query(MarketCycle).count(),2)
        self.assertEqual(s.query(SeasonAccount).count(),28)
        self.assertEqual(s.query(SeasonBudget).filter_by(year=2026).count(),28)
        self.assertGreater(s.query(AcademyProspect).count(),0)
        self.assertGreater(s.query(PlayerMovement).filter_by(kind="transfer").count(),0)
        self.assertEqual(sum(a.transfers_in for a in s.query(SeasonAccount)),sum(a.transfers_out for a in s.query(SeasonAccount)))
        for a in s.query(SeasonAccount):
            self.assertEqual(a.closing,a.opening+a.gate+a.tv+a.sponsors+a.prizes+a.commercial_income+a.international_income+a.transfers_in+a.owner_funding-a.wages-a.operations-a.academy_cost-a.transfers_out-a.facility_cost-a.travel_cost-a.capital_expenditure-a.debt_interest+a.bank_draw-a.bank_principal-a.bank_interest)
            self.assertEqual(a.closing,s.get(TeamFinance,a.team_id).balance)
        for t in s.query(Team):
            roster=[p for p in t.players if p.is_active]
            self.assertEqual(len(roster),25)
            self.assertEqual(len({p.dorsal for p in roster}),25)
            self.assertTrue(all(p.birth_date is not None for p in roster))
        self.assertEqual(before,{m.id:(m.home_score,m.away_score) for m in s.query(Match).filter_by(status=MatchStatus.FINISHED)})
        self.assertFalse(process_offseason(s,"ALO","M",2025))
        self.assertEqual(s.query(SeasonAccount).count(),28)
        contracts=s.query(PlayerContract).filter_by(status="active").all()
        self.assertEqual(len(contracts),28*25)
        expected={t.id:sum(c.annual_wage for c in contracts if c.team_id==t.id) for t in s.query(Team)}
        simulate_alola(s,2026);close_alola(s,2026)
        for a in s.query(SeasonAccount).filter_by(year=2026):
            self.assertEqual(a.wages,expected[a.team_id])
        self.assertEqual(s.query(PlayerContract).filter_by(status="active").count(),28*25)
        self.assertGreater(s.query(PlayerContract).filter_by(status="renewed").count(),0)
        self.assertEqual(s.query(MarketCycle).count(),4)
        self.assertEqual(s.query(SeasonAccount).count(),56)
        self.assertGreater(s.query(AcademyProspect).filter_by(status="graduated").count(),0)

    def test_fifp_frozen_technical(self):
        s=self.s;a,b=s.query(Team).filter_by(gender="M").limit(2).all()
        entrants=[dict(id=t.id,name=t.name,region="ALO",attack=t.attack,defense=t.defense) for t in (a,b)]
        m=match(*entrants,random.Random(2),"Final",date(2026,5,19))
        score=(m["home_score"],m["away_score"])
        value={"year":2026,"gender":"M","seed":1,"tournaments":{"SC":{"entrants":entrants,"matches":[m]}}}
        archive_details(s,value)
        self.assertEqual(score,(m["home_score"],m["away_score"]))
        for side,t,goals in zip(("home","away"),entrants,score):
            self.assertEqual(len(t["squad"]),25)
            self.assertEqual(len(m["technical"]["lineups"][side]["starters"]),11)
            self.assertEqual(sum(e["type"]=="goal" and e["team_id"]==t["id"] for e in m["technical"]["events"]),goals)
        archived=entrants[0]["squad"][0]["name"]
        p=s.get(Player,entrants[0]["squad"][0]["id"]);p.first_name="Changed"
        self.assertEqual(entrants[0]["squad"][0]["name"],archived)

if __name__=="__main__":unittest.main()
