"""Injected transports only; never perform a live provider request."""
import unittest
from unittest.mock import patch
from copy import deepcopy
import guarded_trace as g
import portfolio as p

class GuardedTraceTests(unittest.TestCase):
    def setUp(self):
        self.c=p.demo_config()
        self.c["policy"].update(normal_seconds=60,rapid_seconds=30,max_backoff_seconds=120)
        self.wall=[1000]
        self.elapsed=[0]
    def clock(self):return self.wall[0]
    def monotonic(self):return self.elapsed[0]
    def wait(self,n):self.elapsed[0]+=n
    def run_injected(self, observations, *, mode="live",max_seconds=300):
        seen=[]
        it=iter(observations)
        def source(minimum):
            seen.append(minimum)
            x,stop=next(it)
            if isinstance(x,Exception):raise x
            x=deepcopy(x);x["mode"]=mode
            self.wall[0]=x["observed_at"]
            return x,stop
        result=g.run_cycles(self.c,source,len(observations),mode=mode,clock=self.clock,
                            wait=self.wait,monotonic=self.monotonic,max_seconds=max_seconds)
        return result,seen
    def test_synthetic_demo(self):
        r=g.demo()
        self.assertEqual([x["decision"] for x in r["observations"]],
                         ["BASELINE","BACKOFF","BACKOFF","INVESTIGATE"])
        self.assertTrue(r["all_grounded_tools_verified"])
        self.assertTrue(r["all_failure_states_preserved"])
        self.assertTrue(r["simulated_waits"])
    def test_watermark_passed_to_source_after_incomplete(self):
        x=p.fixture(self.c,103);x["prices"][p.USDC]=None
        r,seen=self.run_injected([(p.fixture(self.c),False),(x,False),(p.fixture(self.c,104),False)],
                                 max_seconds=300)
        self.assertEqual(seen,[None,100,103])
        self.assertEqual([a["last_seen_slot"] for a in r["observations"]],[100,103,104])
        self.assertEqual([a["decision"] for a in r["observations"]],["BASELINE","BACKOFF","INVESTIGATE"])
    def test_regression_rejected(self):
        x=p.fixture(self.c,103);x["prices"][p.USDC]=None
        y=p.fixture(self.c,102);y["observed_at"]=y["balance_at"]=x["observed_at"]+1
        for q in y["prices"].values():q["at"]=y["observed_at"]-10
        r,seen=self.run_injected([(p.fixture(self.c),False),(x,False),(y,False)])
        self.assertEqual(seen,[None,100,103])
        self.assertEqual(r["observations"][-1]["gate_category"],"slot_below_watermark")
        self.assertEqual(r["complete_valuations"],1)
    def test_provider_failure_stops(self):
        x=p.fixture(self.c,103);x["prices"][p.USDC]=None
        r,seen=self.run_injected([(p.fixture(self.c),False),(x,True),(p.fixture(self.c,104),False)])
        self.assertEqual(seen,[None,100])
        self.assertEqual(r["cycles_completed"],2)
        self.assertEqual(r["stop_reason"],"gateway_failure_no_retry")
        self.assertEqual(r["observations"][-1]["gate_status"],"accepted_incomplete")
    def test_cutoff_before_first_call(self):
        called=[]
        r=g.run_cycles(self.c,lambda s:called.append(s),1,mode="live",
                       clock=lambda:g.CUTOFF,monotonic=self.monotonic,wait=self.wait)
        self.assertEqual(called,[])
        self.assertEqual(r["stop_reason"],"local_cutoff_or_clock")
    def test_cycle_and_time_limits(self):
        for cycles,seconds in [(4,300),(True,300),(1,301)]:
            with self.assertRaises(ValueError):
                g.run_cycles(self.c,lambda s:None,cycles,mode="live",max_seconds=seconds)
    def test_no_retry_past_time_budget(self):
        r,seen=self.run_injected([(p.fixture(self.c),False),(p.fixture(self.c,103),False)],max_seconds=10)
        self.assertEqual(seen,[None])
        self.assertEqual(r["stop_reason"],"time_budget")
    def test_source_retains_partial_on_quote_exception(self):
        class Fake:
            mode="live"
            def treasury_prices(self,assets):raise OSError("injected failure")
        x=p.fixture(self.c,103)
        self.wall[0]=x["observed_at"]
        with patch.object(p,"rpc_balances",return_value={k:x[k] for k in ("slot","balance_at","rows")}) as rpc:
            source=g.guarded_source(self.c,Fake(),clock=self.clock,rpc=lambda *a:None)
            obs,stop=source(100)
        self.assertEqual(rpc.call_args.args[1],100)
        self.assertEqual(obs["slot"],103)
        self.assertTrue(all(v is None for v in obs["prices"].values()))
        self.assertTrue(stop)
    def test_source_valid_quotes_and_scope(self):
        x=p.fixture(self.c,103);self.wall[0]=x["observed_at"]
        class Fake:
            mode="live"
            def treasury_prices(self,assets):
                return {a:{"usd":x["prices"][a]["usd"],"at":x["prices"][a]["at"]} for a in assets}
        with patch.object(p,"rpc_balances",return_value={k:x[k] for k in ("slot","balance_at","rows")}):
            obs,stop=g.guarded_source(self.c,Fake(),clock=self.clock,rpc=lambda *a:None)(100)
        self.assertFalse(stop)
        self.assertEqual(obs["prices"],x["prices"])
    def test_source_cutoff_before_rpc(self):
        class Fake:mode="live"
        with patch.object(p,"rpc_balances") as rpc:
            source=g.guarded_source(self.c,Fake(),clock=lambda:g.CUTOFF,rpc=lambda *a:None)
            with self.assertRaises(g.StopReview):source(None)
            rpc.assert_not_called()
    def test_source_cutoff_after_rpc_before_quotes(self):
        class Fake:
            mode="live"
            def treasury_prices(self,assets):raise AssertionError("Must not call")
        def balance(*args,**kwargs):
            self.wall[0]=g.CUTOFF
            return {}
        with patch.object(p,"rpc_balances",side_effect=balance):
            with self.assertRaises(g.StopReview):
                g.guarded_source(self.c,Fake(),clock=self.clock,rpc=lambda *a:None)(None)
    def test_synthetic_gateway_not_allowed(self):
        class Fake:mode="synthetic"
        with self.assertRaises(ValueError):g.guarded_source(self.c,Fake())

if __name__=="__main__":unittest.main()
