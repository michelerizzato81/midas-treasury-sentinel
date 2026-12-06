import copy, unittest
from decimal import Decimal
import sentinel as m
D=Decimal
A="11111111111111111111111111111111"
B="Du3Ysj1wKbxPKkuPPnvzQLQh8oMSVifs3jGZjJWXFmHN"
def fixture(slot=100,lamports=100_000_000_000,price="100",mode="synthetic",age=10):
    t=1000+(slot-100)*60
    return {"mode":mode,"slot":slot,"observed_at":t,"price_at":t-age,"usd_per_sol":price,"rows":{A:{"lamports":lamports,"owner":A,"executable":False}}}
class Tests(unittest.TestCase):
    def setUp(self): self.c=m.config({"accounts":[{"label":"Reserve","address":A}]})
    def base(self): return m.observe(m.initial(),fixture(),self.c)[0]
    def test_baseline(self):
        s,r=m.observe(m.initial(),fixture(),self.c)
        self.assertEqual(r["decision"],"BASELINE")
        self.assertEqual(s["anchors"][A]["sol"],"100")
    def test_valuation_decomposition(self):
        s,r=m.observe(self.base(),fixture(101,90_000_000_000,"90"),self.c)
        d=r["details"][0]
        self.assertEqual(D(d["net_usd"]),D("-1900"))
        self.assertEqual(D(d["balance_effect_usd"])+D(d["price_effect_usd"]),D(d["net_usd"]))
        self.assertEqual(r["decision"],"INVESTIGATE")
    def test_anchor_drift(self):
        s,r=m.observe(self.base(),fixture(101,103_000_000_000),self.c)
        self.assertEqual(r["decision"],"WATCH")
        s,r=m.observe(s,fixture(102,106_000_000_000),self.c)
        self.assertEqual(r["decision"],"INVESTIGATE")
        self.assertEqual(s["anchors"][A]["slot"],102)
    def test_no_duplicate_alert(self):
        s,r=m.observe(self.base(),fixture(101,110_000_000_000),self.c)
        s,r=m.observe(s,fixture(102,110_000_000_000),self.c)
        self.assertEqual(r["alerts"],[])
    def test_stale_price(self):
        with self.assertRaises(ValueError): m.observe(m.initial(),fixture(age=301),self.c)
    def test_future_price(self):
        with self.assertRaises(ValueError): m.observe(m.initial(),fixture(age=-31),self.c)
    def test_nan(self):
        with self.assertRaises(ValueError): m.observe(m.initial(),fixture(price="NaN"),self.c)
    def test_negative_balance(self):
        with self.assertRaises(ValueError): m.observe(m.initial(),fixture(lamports=-1),self.c)
    def test_bool_balance(self):
        with self.assertRaises(ValueError): m.observe(m.initial(),fixture(lamports=True),self.c)
    def test_mode_change(self):
        with self.assertRaises(ValueError): m.observe(self.base(),fixture(101,mode="live"),self.c)
    def test_regressed_slot(self):
        with self.assertRaises(ValueError): m.observe(self.base(),fixture(99),self.c)
    def test_same_slot_inconsistent(self):
        with self.assertRaises(ValueError): m.observe(self.base(),fixture(100,lamports=1),self.c)
    def test_price_same_timestamp_inconsistent(self):
        a=fixture(101,price="99"); a["price_at"]=990
        with self.assertRaises(ValueError): m.observe(self.base(),a,self.c)
    def test_missing_not_zero(self):
        x=fixture(101); x["rows"][A]=None
        s,r=m.observe(self.base(),x,self.c)
        self.assertEqual(r["details"][0]["status"],"missing")
        self.assertEqual(r["alerts"][0]["kind"],"account_missing")
        self.assertNotIn(A,s["anchors"])
        s,r=m.observe(s,fixture(102,0),self.c)
        self.assertEqual(r["details"][0]["sol"],"0")
        self.assertEqual(r["alerts"][0]["kind"],"account_reappeared")
    def test_owner_change(self):
        x=fixture(101); x["rows"][A]["owner"]=B
        s,r=m.observe(self.base(),x,self.c)
        self.assertEqual(r["alerts"][0]["kind"],"metadata_changed")
    def test_failure_retains_evidence(self):
        s=self.base(); old=copy.deepcopy(s)
        new,r=m.failure(s,self.c["policy"],"TestNetwork")
        self.assertEqual(old,s)
        self.assertEqual(new["last_good"],old["last_good"])
        self.assertEqual(r["next_seconds"],240)
    def test_bounded_backoff(self):
        s=self.base()
        for _ in range(25): s,r=m.failure(s,self.c["policy"],"TestNetwork")
        self.assertEqual(r["next_seconds"],900)
    def test_recovery(self):
        s,r=m.failure(self.base(),self.c["policy"],"TestNetwork")
        s,r=m.observe(s,fixture(101),self.c)
        self.assertEqual(r["alerts"][0]["kind"],"source_recovered")
        self.assertEqual(s["failures"],0)
    def test_run_cycle_fail_closed(self):
        def down(*a): raise OSError("test")
        old=self.base()
        new,r=m.run_cycle(old,self.c,down)
        self.assertEqual(r["decision"],"BACKOFF")
        self.assertEqual(old["last_good"],new["last_good"])
    def test_duplicate_address(self):
        with self.assertRaises(ValueError): m.config({"accounts":[{"label":"a","address":A},{"label":"b","address":A}]})
    def test_invalid_policy(self):
        with self.assertRaises(ValueError): m.policy({"rapid_seconds":1})
    def test_invalid_address(self):
        with self.assertRaises(ValueError): m.public_address("invalid!")
    def test_provider_adapter(self):
        calls=[]
        def fetch(url,payload=None,headers=None):
            calls.append((url,payload,headers))
            if url.startswith(m.CG): return {"solana":{"usd":D("75.5"),"last_updated_at":990}}
            return {"id":1,"result":{"context":{"slot":123},"value":[{"lamports":10,"owner":A,"executable":False}]}}
        x=m.collect(self.c,"SYNTHETIC_TEST_PLACEHOLDER",minimum_slot=120,fetch=fetch,clock=lambda:1000)
        self.assertEqual(x["slot"],123)
        self.assertEqual(x["usd_per_sol"],"75.5")
        self.assertEqual(calls[1][1]["params"][1]["commitment"],"finalized")
        self.assertEqual(calls[1][1]["params"][1]["minContextSlot"],120)
        self.assertEqual(len(calls),2)
    def test_adapter_bad_flag(self):
        def fetch(url,payload=None,headers=None):
            if url.startswith(m.CG): return {"solana":{"usd":100,"last_updated_at":990}}
            return {"id":1,"result":{"context":{"slot":123},"value":[{"lamports":10,"owner":A,"executable":"false"}]}}
        with self.assertRaises(ValueError): m.collect(self.c,"SYNTHETIC_TEST_PLACEHOLDER",fetch=fetch)
    def test_demo_transitions(self):
        self.assertEqual([r["decision"] for r in m.demo()["reports"]],["BASELINE","INVESTIGATE","BACKOFF","INVESTIGATE"])
if __name__=="__main__": unittest.main()
