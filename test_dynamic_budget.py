import unittest
from types import SimpleNamespace as NS
from dynamic_budget import make_plan, salary_quote, available_transfer, transfer_price, can_recruit
from models import get_engine, init_db, get_session, SeasonBudget
from sqlalchemy import inspect

class DynamicBudgetTests(unittest.TestCase):
    def test_cash_is_not_revenue_and_reserve_is_protected(self):
        a=NS(gate=300000,tv=400000,sponsors=300000,commercial_income=100000,
             operations=170000,academy_cost=50000,facility_cost=50000,travel_cost=20000,
             prizes=9000000,transfers_in=9000000,owner_funding=9000000,bank_draw=9000000,transfers_out=0)
        little=make_plan(a,1000000,1000000,100000,0)
        rich=make_plan(a,1000000,1000000,9000000,0)
        self.assertEqual(little["expected_revenue"],rich["expected_revenue"])
        self.assertGreater(rich["payroll_limit"],little["payroll_limit"])
        self.assertEqual(little["transfer_limit"],0)
        self.assertGreater(rich["transfer_limit"],0)
        self.assertLess(rich["payroll_limit"],rich["expected_revenue"])
        plan=NS(**rich)
        self.assertEqual(available_transfer(plan,a,plan.cash_reserve+500,500,1000000),0)
        a.transfers_out=plan.transfer_limit
        self.assertEqual(available_transfer(plan,a,99999999,0,1000000),0)
        self.assertEqual(make_plan(a,1000000,1000000,9999999,0,True)["transfer_limit"],0)
    def test_salary_and_lower_tier_market(self):
        p=NS(overall=80,is_titular=True,birth_date=None)
        small=NS(payroll_limit=200000);large=NS(payroll_limit=500000)
        self.assertGreater(salary_quote(p,2026,large,[],None,20000),salary_quote(p,2026,small,[],None,20000))
        self.assertLessEqual(transfer_price(p,2026,50000,200000),11000)
    def test_additive_table(self):
        engine=get_engine("sqlite://");init_db(engine)
        self.assertIn("season_budgets",inspect(engine).get_table_names())
        with get_session(engine) as s:self.assertEqual(s.query(SeasonBudget).count(),0)
        engine.dispose()

if __name__=="__main__":unittest.main()
