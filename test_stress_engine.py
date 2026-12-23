import unittest
from stress_engine import *
class StressTests(unittest.TestCase):
 def test_deterministic(self):
  self.assertEqual(simulate(SCENARIOS[0],100,5),simulate(SCENARIOS[0],100,5))
 def test_zero_risk(self):
  s=Scenario('flat',0,0,1,0,0,0,1);r=simulate(s,20,3)
  self.assertEqual(r['market_loss_var95_usd'],0)
  self.assertEqual(r['any_day_cash_shortfall_pct'],0)
  self.assertEqual(r['terminal_liquidity_p05_usd'],50000)
 def test_forced_shortfall(self):
  s=Scenario('cash drain',0,0,1,60000,0,0,1);r=simulate(s,20,1)
  self.assertEqual(r['any_day_cash_shortfall_pct'],100)
  self.assertEqual(r['peak_shortfall_p95_usd'],10000)
 def test_market_vs_operating_flows(self):
  s=Scenario('flat',0,0,1,60000,0,0,1);r=simulate(s,20,1)
  self.assertEqual(r['market_loss_es95_usd'],0)
 def test_quantile_and_tail(self):
  r=simulate(SCENARIOS[2],200,10);self.assertGreaterEqual(r['market_loss_es95_usd'],r['market_loss_var95_usd'])
  self.assertTrue(all(x['p05']<=x['median']<=x['p95'] for x in r['liquidity_path']))
 def test_invalid(self):
  with self.assertRaises(ValueError):simulate(SCENARIOS[0],0)
 def test_reserve_prob_at_least_cash(self):
  r=simulate(SCENARIOS[2],200,30);self.assertGreaterEqual(r['any_day_reserve_breach_pct'],r['any_day_cash_shortfall_pct'])
