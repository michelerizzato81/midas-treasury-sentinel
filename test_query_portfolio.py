import unittest, json
from decimal import Decimal as D
import portfolio,ask
class Tests(unittest.TestCase):
    def setUp(self): self.reports=portfolio.demo()["reports"]
    def test_runway_query(self):
        r=ask.execute(self.reports[1],"runway")
        self.assertEqual(D(r["result"]["indicative_months"]),D("4.5"))
        self.assertEqual(r["mode"],"synthetic")
    def test_allocation_missing_price(self):
        r=ask.execute(self.reports[2],"allocation")
        self.assertFalse(r["result"]["valuation_complete"])
        self.assertIsNone(r["result"]["total_usd"])
    def test_new_events_query(self):
        r=ask.execute(self.reports[3],"events")
        self.assertTrue(any(x["kind"]=="source_recovered" for x in r["result"]["new_events"]))
    def test_local_model_tool(self):
        def fake(p): return {"message":{"content":json.dumps({"tool":"runway"})}}
        t,a=ask.route("How many months of runway?","local-test",fake)
        self.assertEqual(ask.execute(self.reports[0],t,a)["result"]["indicative_months"],"10")
    def test_numeric_bound(self):
        for v in ("1e999999999","1e-999999999","NaN","-1"):
            with self.assertRaises((ValueError,ArithmeticError)): portfolio.positive(v)
if __name__=="__main__": unittest.main()
