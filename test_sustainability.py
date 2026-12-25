import unittest
from types import SimpleNamespace as NS
from club_management import operating_cost
from commercial_economy import market_factor,reference_capacity,ticket_price
from institution_management import distribute_dividends
from models import *

class SustainabilityTests(unittest.TestCase):
    def test_market_distinction_and_operations(self):
        self.assertEqual(market_factor("TES","F"),1)
        self.assertEqual(market_factor("PAL","F"),1)
        self.assertLess(market_factor("JHT","F"),market_factor("TES","F"))
        self.assertLess(reference_capacity("JHT","F",1),reference_capacity("TES","F",1))
        p=NS(training_level=4,academy_level=4)
        a=operating_cost(100000,1,p,"JHT","M",2025,1)
        self.assertEqual(a,operating_cost(100000,1,p,"JHT","M",2025,1))
        self.assertGreater(a[0],24000)
        self.assertGreaterEqual(a[0],a[1])
    def test_distribution_and_safeguards(self):
        t=NS(id=1,gender="M",parent_team_id=None,is_active=True)
        state=NS(owner_type="private",status="solvent",deficit_years=0)
        a=NS(gate=400000,tv=0,sponsors=0,prizes=0,commercial_income=0,international_income=0,
          wages=100000,operations=50000,academy_cost=0,facility_cost=0,travel_cost=0,debt_interest=0,bank_interest=0,
          capital_expenditure=50000,closing=1000000,dividends=0)
        f=NS(balance=a.closing)
        args=(state,[t],{1:a},{1:f},{1:100000})
        ctrl=NS(status="clear");nextdiv={"M":{1:1}}
        self.assertEqual(distribute_dividends(*args,1,0,0,ctrl,nextdiv),0)
        self.assertEqual(distribute_dividends(*args,0,0,1,ctrl,nextdiv),0)
        state.owner_type="association"
        self.assertEqual(distribute_dividends(*args,0,0,0,ctrl,nextdiv),0)
        state.owner_type="private"
        self.assertEqual(distribute_dividends(*args,0,0,0,ctrl,nextdiv),20000)
        self.assertEqual(a.closing,980000);self.assertEqual(f.balance,a.closing);self.assertEqual(a.dividends,20000)
if __name__=="__main__":unittest.main()
