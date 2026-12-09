"""Counterfactual tests: bounded synthetic observations and exact inequalities."""
from copy import deepcopy
from fractions import Fraction as F
import random
import unittest
from unittest.mock import patch
import counterfactual as cf
import evidence_gate as gate
import guarded_trace as g
import mission_review as mission
import portfolio as p

class Tests(unittest.TestCase):
    def setUp(self):
        self.c=p.demo_config()
        self.x=p.fixture(self.c)
    def analyze(self,c=None,x=None):
        c=self.c if c is None else c;x=self.x if x is None else x
        state,r=gate.advance(gate.initial(c),c,x,received_at=x["observed_at"])
        return cf.analyze(c,state["agent"]["last_good"],r)
    def test_baseline(self):
        d=self.analyze();r=d["runway"]
        self.assertEqual(r["runway_months_exact"],"10")
        self.assertEqual(r["required_reserve_usd_exact"],"12000")
        self.assertEqual(r["margin_usd_exact"],"8000")
        self.assertEqual(r["critical_price_usd_exact"],"3/5")
        self.assertEqual(r["minimum_raw_loss_to_breach"],"8000000001")
        self.assertEqual(d["status"],"available_at_observation")
    def test_strict_runway_boundary(self):
        d=cf.snapshot(self.c,self.x)
        self.assertFalse(cf.evaluate(d,self.c,{p.USDC:"0.6"})["runway_breach"])
        self.assertTrue(cf.evaluate(d,self.c,{p.USDC:"0.599999"})["runway_breach"])
        self.assertFalse(cf.evaluate(d,self.c,{p.USDC:"0.600001"})["runway_breach"])
    def test_minimum_raw_loss_exact(self):
        raw=next(s["address"] for s in self.c["accounts"] if s["asset"]==p.USDC)
        for n,expected in [(12000000000,False),(11999999999,True),(12000000001,False)]:
            x=deepcopy(self.x);x["rows"][raw]["raw"]=str(n)
            r=self.analyze(x=x)["runway"]
            self.assertEqual(r["status"]=="below_policy",expected)
    def test_minimal_concentration_boundary(self):
        a=next(r for r in self.analyze()["concentration"] if r["asset"]=="SOL")
        self.assertEqual(a["price_at_equality_usd_exact"],"975/2")
        d=cf.snapshot(self.c,self.x)
        boundary=F(a["price_at_equality_usd_exact"])/d["price"]["SOL"]
        self.assertNotIn("SOL",cf.evaluate(d,self.c,{"SOL":boundary})["concentration_breaches"])
        self.assertIn("SOL",cf.evaluate(d,self.c,{"SOL":boundary+F(1,100000)})["concentration_breaches"])
    def test_reserve_restriction_excludes_not_zero_nav(self):
        d=cf.snapshot(self.c,self.x)
        base=cf.evaluate(d,self.c)
        out=cf.evaluate(d,self.c,restricted=[d["eligible"][0]["label"]])
        self.assertEqual(out["total"],base["total"])
        self.assertEqual(out["reserve"],0)
        self.assertTrue(out["runway_breach"])
    def test_frozen_and_delegated(self):
        a=next(s["address"] for s in self.c["accounts"] if s["runway_eligible"])
        for k,v in [("state","frozen"),("delegated",True)]:
            x=deepcopy(self.x);x["rows"][a][k]=v
            r=self.analyze(x=x)["runway"]
            self.assertEqual(r["eligible_raw"],"0")
            self.assertIsNone(r["critical_price_usd_exact"])
            self.assertEqual(r["single_reserve_restrictions"][0]["status"],"already_excluded")
    def test_two_reserves(self):
        c=deepcopy(self.c)
        s=deepcopy(next(s for s in c["accounts"] if s["runway_eligible"]))
        s.update(address=p.synthetic_address("second reserve"),label="Second reserve")
        c["accounts"].append(s)
        x=p.fixture(c,usdc="7000")
        r=self.analyze(c,x)["runway"]
        self.assertEqual(r["eligible_value_usd_exact"],"14000")
        self.assertEqual(len(r["single_reserve_restrictions"]),2)
        self.assertTrue(all(v["runway_breach"] for v in r["single_reserve_restrictions"]))
    def test_peg_strict_edges(self):
        for price,breach in [("0.98",False),("1.02",False),("0.979999",True),("1.020001",True)]:
            r=self.analyze(x=p.fixture(self.c,usdcprice=price))["usdc_reference"]
            self.assertEqual(r["breached"],breach)
    def test_zero_total(self):
        d=self.analyze(x=p.fixture(self.c,sol="0",msol="0",usdc="0"))
        self.assertTrue(all(r["status"]=="undefined_zero_total" for r in d["concentration"]))
        self.assertEqual(d["runway"]["status"],"below_policy")
    def test_only_positive_asset(self):
        d=self.analyze(x=p.fixture(self.c,sol="100",msol="0",usdc="0"))
        a=next(r for r in d["concentration"] if r["asset"]=="SOL")
        self.assertEqual(a["status"],"only_positive_asset_already_breached")
        self.assertTrue(a["breached"])
        self.assertIsNone(a["price_at_equality_usd_exact"])
    def test_threshold_100(self):
        self.c["max_asset_percent"]="100"
        d=self.analyze()
        self.assertTrue(all(r["status"]=="limit_100_percent" and not r["breached"] for r in d["concentration"]))
    def test_runway_not_configured(self):
        self.c["monthly_expense_usd"]=None
        self.assertEqual(self.analyze()["runway"]["status"],"not_configured")
    def test_no_usdc(self):
        self.c["accounts"]=[s for s in self.c["accounts"] if s["asset"]!=p.USDC]
        d=self.analyze(x=p.fixture(self.c))
        self.assertIsNone(d["usdc_reference"])
        self.assertEqual(d["runway"]["status"],"not_configured")
        self.assertEqual(len(d["joint_price_grid"]),5)
    def test_missing_and_rejected_do_not_show_old_frontier(self):
        state,r=gate.advance(gate.initial(self.c),self.c,self.x,received_at=1000)
        x=p.fixture(self.c,101);x["prices"][p.USDC]=None
        state,r=gate.advance(state,self.c,x,received_at=x["observed_at"])
        for r in (r,gate.unavailable(state,self.c)[1]):
            z=cf.analyze(self.c,state["agent"]["last_good"],r)
            self.assertEqual(z["status"],"unavailable")
            self.assertNotIn("runway",z)
            self.assertNotIn("joint_price_grid",z)
    def test_report_and_observation_mismatch(self):
        state,r=gate.advance(gate.initial(self.c),self.c,self.x,received_at=1000)
        for key in ("slot","observed_at"):
            x=deepcopy(self.x);x[key]+=1
            with self.assertRaises(ValueError):cf.analyze(self.c,x,r)
        r=deepcopy(r);r["allocation"][0]["usd"]="0"
        with self.assertRaises(ValueError):cf.analyze(self.c,self.x,r)
    def test_invalid_factors(self):
        d=cf.snapshot(self.c,self.x)
        for factors in ({"SOL":"0"},{"SOL":"-1"},{"SOL":"11"},{"unknown":"1"}):
            with self.assertRaises(ValueError):cf.evaluate(d,self.c,factors)
        with self.assertRaises(ValueError):cf.evaluate(d,self.c,restricted=["unknown"])
    def test_exact_raw_boundaries_random(self):
        rng=random.Random(20261209)
        for i in range(256):
            c=deepcopy(self.c);c["max_asset_percent"]=str(rng.randrange(10,100))
            c["monthly_expense_usd"]=str(rng.randrange(1,5000))
            c["minimum_runway_months"]=str(rng.randrange(1,12))
            x=p.fixture(c,sol=str(rng.randrange(1,1000)),msol=str(rng.randrange(1,1000)),
                        usdc=str(rng.randrange(1,50000)),solprice=str(rng.randrange(1,500)),msolprice=str(rng.randrange(1,600)),
                        usdcprice=str(rng.randrange(75,126)/100))
            d=cf.snapshot(c,x);base=cf.evaluate(d,c);t=F(c["max_asset_percent"])/100
            for row in cf.concentration_frontiers(d,c,base):
                a=row["asset"];n=int(row["first_breaching_raw"])
                other=sum(v for asset,v in base["values"].items() if asset!=a)
                price=d["price"][a];scale=10**d["decimals"][a]
                self.assertGreater((1-t)*n*price,t*other*scale)
                self.assertLessEqual((1-t)*(n-1)*price,t*other*scale)
            runway=cf.runway_frontier(d,c,base)
            n=int(runway["minimum_eligible_raw_at_current_price"])
            target=F(c["monthly_expense_usd"])*F(c["minimum_runway_months"])*10**6
            self.assertGreaterEqual(n*d["price"][p.USDC],target)
            self.assertLess((n-1)*d["price"][p.USDC],target)
    def test_grid_matches_original_policy(self):
        # Independent comparison using the existing Decimal engine on a set
        # of synthetic counterfactual observations; no gate state is changed.
        from decimal import Decimal
        d=self.analyze()
        for row in d["joint_price_grid"]:
            x=deepcopy(self.x)
            for a,q in x["prices"].items():
                q["usd"]=format(Decimal(q["usd"])*Decimal(row["usdc_price_factor"] if a==p.USDC else row["non_usdc_price_factor"]),"f")
            _,r=gate.advance(gate.initial(self.c),self.c,x,received_at=x["observed_at"])
            self.assertEqual(F(r["total_usd"]),F(row["total_usd_exact"]))
            self.assertEqual(F(r["runway"]["indicative_months"]),F(row["runway_months_exact"]))
            self.assertEqual(any(a["kind"]=="runway_below_policy" for a in r["alerts"]),row["runway_breach"])
            self.assertEqual(any(a["kind"]=="usdc_price_deviation" for a in r["alerts"]),row["usdc_deviation"])
            self.assertEqual(sorted(a["asset"] for a in r["alerts"] if a["kind"]=="concentration_limit"),row["concentration_breaches"])
    def test_deterministic(self):
        self.assertEqual(cf.demo(),cf.demo())
    def test_integration_no_extra_collection_or_changed_decision(self):
        def run(enabled):
            calls=[];waits=[];wall=[1000];elapsed=[0]
            vals=[p.fixture(self.c),p.fixture(self.c,101)]
            vals[1]["prices"][p.USDC]=None
            def source(minimum):
                v=vals[len(calls)];calls.append(minimum);wall[0]=v["observed_at"];return v,False
            def wait(n):waits.append(n);elapsed[0]+=n
            result=g.run_cycles(self.c,source,2,mode="synthetic",clock=lambda:wall[0],
                                wait=wait,monotonic=lambda:elapsed[0],counterfactual=enabled)
            return result,calls,waits
        a,ac,aw=run(False);b,bc,bw=run(True)
        self.assertEqual((ac,aw),(bc,bw))
        self.assertEqual(b["observations"][0]["counterfactual"]["status"],"available_at_observation")
        self.assertEqual(b["observations"][1]["counterfactual"]["status"],"unavailable")
        for r in b["observations"]:r.pop("counterfactual")
        self.assertEqual(a,b)
    def test_live_requires_private_mission(self):
        with patch("sys.argv",["guarded_trace.py","--live","--counterfactual"]):
            with self.assertRaises(SystemExit) as ex:g.main()
            self.assertEqual(ex.exception.code,2)

if __name__=="__main__":unittest.main()
