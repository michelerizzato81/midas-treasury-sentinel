"""Regression tests for the temporal evidence gate; no network or credentials."""
import unittest
from copy import deepcopy
import portfolio as p
import evidence_gate as g

class GateTests(unittest.TestCase):
    def setUp(self):
        self.c=p.demo_config()
        self.s=g.initial(self.c)
    def obs(self,slot=100,**kw):
        return p.fixture(self.c,slot,**kw)
    def accept(self,x,received=None):
        self.s,r=g.advance(self.s,self.c,x,received_at=x["observed_at"] if received is None else received)
        return r
    def missing(self,slot):
        x=self.obs(slot)
        x["prices"][p.USDC]=None
        return x
    def assert_retained(self,before):
        for k in g.RETAINED:self.assertEqual(self.s["agent"][k],before["agent"][k],k)
    def test_initial_and_watch(self):
        self.assertEqual(self.accept(self.obs())["decision"],"BASELINE")
        self.assertEqual(self.accept(self.obs(101))["decision"],"WATCH")
    def test_original_regression_reproduced(self):
        s=p.initial(self.c)
        s,_=p.step(s,self.c,self.obs(100))
        s,_=p.step(s,self.c,self.missing(103))
        s,r=p.step(s,self.c,self.obs(102))
        self.assertEqual(r["decision"],"INVESTIGATE")
        self.assertEqual(s["last_good"]["slot"],102)
    def test_reject_older_than_incomplete(self):
        self.accept(self.obs()); before=deepcopy(self.s)
        r=self.accept(self.missing(103)); self.assertEqual(r["decision"],"BACKOFF")
        self.assert_retained(before); self.assertEqual(self.s["watermark"]["slot"],103)
        r=self.accept(self.obs(102)); self.assertEqual(r["gate"]["category"],"slot_below_watermark")
        self.assert_retained(before)
        self.assertEqual(self.accept(self.obs(104))["decision"],"INVESTIGATE")
    def test_replayed_observation_not_recovery(self):
        x=self.obs(); self.accept(x)
        self.s,_=g.unavailable(self.s,self.c); before=deepcopy(self.s)
        r=self.accept(x); self.assertEqual(r["gate"]["category"],"observation_not_new")
        self.assert_retained(before); self.assertEqual(self.s["agent"]["failures"],2)
    def test_quote_watermark_across_missing(self):
        self.accept(self.obs()); x=self.missing(103);self.accept(x)
        y=self.obs(104)
        y["prices"]["SOL"]["at"]=x["prices"]["SOL"]["at"]-1
        self.assertEqual(self.accept(y)["gate"]["category"],"quote_below_or_conflicts_with_watermark")
    def test_same_timestamp_conflicting_quote(self):
        self.accept(self.obs());x=self.missing(103);self.accept(x)
        y=self.obs(104,solprice="99")
        y["prices"]["SOL"]["at"]=x["prices"]["SOL"]["at"]
        self.assertEqual(self.accept(y)["gate"]["category"],"quote_below_or_conflicts_with_watermark")
    def test_same_slot_row_conflict_after_incomplete(self):
        self.accept(self.obs());self.accept(self.missing(103))
        y=self.obs(103,sol="99");y["observed_at"]+=1;y["balance_at"]+=1
        self.assertEqual(self.accept(y)["gate"]["category"],"same_slot_account_conflict")
    def test_same_slot_new_poll_valid(self):
        self.accept(self.obs()); x=self.obs()
        x["observed_at"]+=1;x["balance_at"]+=1
        self.assertEqual(self.accept(x)["gate"]["status"],"accepted_complete")
    def test_age_and_future(self):
        x=self.obs()
        for delta in (-1,61):
            self.assertEqual(self.accept(x,x["observed_at"]+delta)["gate"]["category"],"observation_age")
        self.assertIsNone(self.s["watermark"])
    def test_incomplete_preserves_economic_anchors(self):
        self.accept(self.obs());before=deepcopy(self.s)
        x=self.obs(101,sol="50",usdc="0");x["prices"][p.USDC]=None
        self.assertEqual(self.accept(x)["gate"]["status"],"accepted_incomplete")
        self.assert_retained(before)
    def test_unavailable_backoff_cap(self):
        for i in range(1,12):
            self.s,r=g.unavailable(self.s,self.c)
            self.assertEqual(r["next_seconds"],min(900,120*2**min(i,10)))
        self.assertIsNone(self.s["watermark"])
    def test_invalid_mode_and_scope(self):
        x=self.obs();x["mode"]="live"
        self.assertEqual(self.accept(x)["gate"]["category"],"mode_mismatch")
        changed=deepcopy(self.c);changed["max_asset_percent"]="90"
        with self.assertRaises(ValueError):g.advance(self.s,changed,self.obs(),received_at=1000)
    def test_invalid_observation_no_watermark_poisoning(self):
        self.accept(self.obs());before=deepcopy(self.s)
        x=self.obs(103);x["prices"]["SOL"]["usd"]="-1"
        self.assertEqual(self.accept(x)["gate"]["category"],"invalid_normalized_observation")
        self.assertEqual(self.s["watermark"],before["watermark"])
        self.assert_retained(before)
    def test_inputs_not_mutated(self):
        x=self.obs(); before=deepcopy(x);state=deepcopy(self.s)
        new,_=g.advance(self.s,self.c,x,received_at=1000)
        self.assertEqual(x,before);self.assertEqual(self.s,state)
        x["prices"]["SOL"]["usd"]="1"
        self.assertEqual(new["agent"]["last_good"]["prices"]["SOL"]["usd"],"100")
    def test_recovery_after_missing_and_unavailable(self):
        self.accept(self.obs());self.accept(self.missing(101));self.s,_=g.unavailable(self.s,self.c)
        r=self.accept(self.obs(102))
        self.assertEqual(r["decision"],"INVESTIGATE")
        self.assertEqual(r["new_events"],[{"kind":"source_recovered"}])
        self.assertEqual(self.accept(self.obs(103))["decision"],"WATCH")
    def test_restricted_runway(self):
        self.accept(self.obs()); x=self.obs(101)
        addr=next(a["address"] for a in self.c["accounts"] if a["asset"]==p.USDC)
        x["rows"][addr]["delegated"]=True
        r=self.accept(x)
        self.assertEqual(r["runway"]["eligible_usdc_value_usd"],"0")
        self.assertEqual(r["decision"],"INVESTIGATE")
        self.assertIn("runway_account_restricted",{a["kind"] for a in r["alerts"]})
    def test_balance_clock_regressed(self):
        self.accept(self.obs()); x=self.missing(103);self.accept(x)
        y=self.obs(104);y["observed_at"]=x["observed_at"]+1;y["balance_at"]=x["balance_at"]-1
        for quote in y["prices"].values():quote["at"]=y["observed_at"]-10
        self.assertEqual(self.accept(y)["gate"]["category"],"balance_clock_regressed")
    def test_receipt_clock_regressed(self):
        self.accept(self.obs(),1050)
        x=self.obs();x["observed_at"]+=1;x["balance_at"]+=1
        self.assertEqual(self.accept(x,1049)["gate"]["category"],"receipt_clock_regressed")

if __name__=="__main__":unittest.main()
