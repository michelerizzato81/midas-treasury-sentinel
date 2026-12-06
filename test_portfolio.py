import copy, unittest
from decimal import Decimal as D
import portfolio as m
class Tests(unittest.TestCase):
    def setUp(self):
        self.c=m.demo_config()
        self.x=m.fixture(self.c)
        self.sol,self.ms,self.us=self.c["accounts"]
    def base(self): return m.step(m.initial(self.c),self.c,self.x)[0]
    def y(self,**kw): return m.fixture(self.c,101,**kw)
    def test_baseline(self):
        s,r=m.step(m.initial(self.c),self.c,self.x)
        self.assertEqual(r["decision"],"BASELINE")
        self.assertEqual(D(r["total_usd"]),D("36250"))
        self.assertEqual(D(r["runway"]["indicative_months"]),10)
    def test_allocation_sum(self):
        r=m.report(self.c,self.x)
        self.assertAlmostEqual(sum(D(a["percent"]) for a in r["allocation"]),D(100))
    def test_runway_uses_market_price(self):
        r=m.report(self.c,self.y(usdcprice=".95"))
        self.assertEqual(D(r["runway"]["indicative_months"]),D("9.5"))
    def test_runway_without_budget(self):
        c={**self.c,"monthly_expense_usd":None}
        self.assertIsNone(m.report(c,self.x)["runway"]["indicative_months"])
    def test_runway_frozen(self):
        x=self.y(); x["rows"][self.us["address"]]["state"]="frozen"
        r=m.report(self.c,x)
        self.assertEqual(D(r["runway"]["eligible_usdc_value_usd"]),0)
        self.assertTrue(any(a["kind"]=="runway_account_restricted" for a in r["alerts"]))
    def test_delegated_excluded(self):
        x=self.y(); x["rows"][self.us["address"]]["delegated"]=True
        self.assertEqual(D(m.report(self.c,x)["runway"]["indicative_months"]),0)
    def test_depeg(self):
        _,r=m.step(self.base(),self.c,self.y(usdcprice=".95"))
        self.assertTrue(any(a["kind"]=="usdc_price_deviation" for a in r["new_events"]))
    def test_decline_attribution(self):
        r=m.report(self.c,self.y(sol="90",solprice="90"),self.x)
        row=r["details"][0]
        self.assertEqual(D(row["net_usd"]),D("-1900"))
        self.assertEqual(D(row["balance_effect_usd"]),D("-1000"))
        self.assertEqual(D(row["price_effect_usd"]),D("-900"))
    def test_partial_price_not_total(self):
        x=self.y(); x["prices"][m.USDC]=None
        old=self.base(); new,r=m.step(old,self.c,x)
        self.assertFalse(r["valuation_complete"])
        self.assertIsNone(r["total_usd"])
        self.assertIsNone(r["runway"]["indicative_months"])
        self.assertTrue(all(a["percent"] is None for a in r["allocation"]))
        self.assertEqual(new["last_good"],old["last_good"])
        self.assertEqual(new["position_anchors"],old["position_anchors"])
        self.assertEqual(r["decision"],"BACKOFF")
    def test_missing_account_not_zero(self):
        x=self.y(); x["rows"][self.sol["address"]]={"status":"missing"}
        r=m.report(self.c,x)
        self.assertIsNone(r["total_usd"]); self.assertIsNone(r["details"][0]["quantity"])
    def test_invalid_account_not_zero(self):
        x=self.y(); x["rows"][self.ms["address"]]={"status":"invalid"}
        self.assertFalse(m.report(self.c,x)["valuation_complete"])
    def test_zero_observed_balance(self):
        r=m.report(self.c,self.y(sol="0",msol="0",usdc="0"))
        self.assertEqual(D(r["total_usd"]),0)
        self.assertTrue(r["valuation_complete"])
        self.assertTrue(all(a["percent"] is None for a in r["allocation"]))
    def test_concentration(self):
        r=m.report(self.c,self.y(sol="10000"))
        self.assertTrue(any(a["kind"]=="concentration_limit" for a in r["alerts"]))
    def test_regressed_slot(self):
        with self.assertRaises(ValueError): m.report(self.c,self.x,self.y())
    def test_same_slot_changes(self):
        x=m.fixture(self.c,sol="90")
        with self.assertRaises(ValueError): m.report(self.c,x,self.x)
    def test_stale_price(self):
        x=self.y(); x["prices"]["SOL"]["at"]=1
        with self.assertRaises(ValueError): m.report(self.c,x)
    def test_same_time_inconsistent_price(self):
        x=self.y(solprice="90"); x["prices"]["SOL"]["at"]=self.x["prices"]["SOL"]["at"]
        with self.assertRaises(ValueError): m.report(self.c,x,self.x)
    def test_mode_mismatch(self):
        x=self.y(); x["mode"]="live"
        with self.assertRaises(ValueError): m.report(self.c,x,self.x)
    def test_scope_mismatch(self):
        c={**self.c,"monthly_expense_usd":"1000"}
        with self.assertRaises(ValueError): m.step(self.base(),c,self.y())
    def test_deduplicate_addresses(self):
        with self.assertRaises(ValueError): m.cfg({"accounts":[self.sol,self.sol]})
    def test_wrong_usdc_decimals(self):
        with self.assertRaises(ValueError): m.cfg({"accounts":[{**self.us,"decimals":9}]})
    def test_runway_requires_authority(self):
        with self.assertRaises(ValueError): m.cfg({"accounts":[{**self.us,"expected_authority":None}]})
    def test_unknown_stablecoin(self):
        with self.assertRaises(ValueError): m.cfg({"accounts":[{**self.ms,"runway_eligible":True}]})
    def test_token_as_sol_rejected(self):
        with self.assertRaises(ValueError): m.decode_account(self.sol,{"owner":m.TOKEN,"lamports":1,"executable":False})
    def token(self):
        return {"owner":m.TOKEN,"lamports":2039280,"executable":False,"data":{"program":"spl-token","parsed":{"type":"account","info":{"owner":self.us["expected_authority"],"mint":m.USDC,"isNative":False,"state":"initialized","tokenAmount":{"amount":"123456789","decimals":6}}}}}
    def test_exact_raw_amount(self):
        v=m.decode_account(self.us,self.token())
        self.assertEqual(m.amount(self.us,v),D("123.456789"))
    def test_wrong_mint(self):
        v=self.token(); v["data"]["parsed"]["info"]["mint"]=m.MSOL
        with self.assertRaises(ValueError): m.decode_account(self.us,v)
    def test_wrong_authority(self):
        v=self.token(); v["data"]["parsed"]["info"]["owner"]=m.SYSTEM
        with self.assertRaises(ValueError): m.decode_account(self.us,v)
    def test_wrong_program(self):
        v=self.token(); v["owner"]=m.TOKEN_2022
        with self.assertRaises(ValueError): m.decode_account(self.us,v)
    def test_wrapped_sol_rejected(self):
        with self.assertRaises(ValueError): m.cfg({"accounts":[{**self.ms,"mint":m.WSOL}]})
    def test_amount_overflow(self):
        v=self.token(); v["data"]["parsed"]["info"]["tokenAmount"]["amount"]=str(2**64)
        with self.assertRaises(ValueError): m.decode_account(self.us,v)
    def test_token_precision_mismatch(self):
        v=self.token(); v["data"]["parsed"]["info"]["tokenAmount"]["decimals"]=9
        with self.assertRaises(ValueError): m.decode_account(self.us,v)
    def test_rpc_single_slot(self):
        c=m.cfg({"accounts":[self.sol,self.us]})
        def fetch(url,payload=None,headers=None):
            self.assertEqual(payload["method"],"getMultipleAccounts")
            self.assertEqual(payload["params"][1]["commitment"],"finalized")
            self.assertEqual(payload["params"][1]["minContextSlot"],123)
            return {"id":1,"result":{"context":{"slot":124},"value":[{"owner":m.SYSTEM,"lamports":10,"executable":False},self.token()]}}
        b=m.rpc_balances(c,123,fetch,lambda:1000)
        self.assertEqual(b["slot"],124)
        self.assertTrue(all(r["status"]=="observed" for r in b["rows"].values()))
    def test_cg_mint_price_adapter(self):
        calls=[]
        def fetch(url,payload=None,headers=None):
            calls.append(url)
            if url.startswith(m.CG_TOKENS):
                return {m.USDC:{"usd":D(".99"),"last_updated_at":990},m.MSOL.lower():{"usd":100,"last_updated_at":990}}
            return {"solana":{"usd":100,"last_updated_at":990}}
        quotes=m.cg_prices(self.c,"SYNTHETIC_TEST_PLACEHOLDER",fetch,lambda:1000)
        self.assertEqual(quotes[m.USDC]["usd"],"0.99")
        self.assertIsNone(quotes[m.MSOL])
        self.assertEqual(len(calls),2)
    def test_missing_key_no_network(self):
        def fetch(*a,**kw): self.fail("Unexpected network request")
        with self.assertRaises(ValueError): m.cg_prices(self.c,None,fetch)
    def test_cancelled_changes_detected(self):
        # Total unchanged: native SOL loses 1000 USD while USDC increases 1000 USD.
        s,r=m.step(self.base(),self.c,self.y(sol="90",usdc="21000"))
        self.assertEqual(D(r["total_usd"]),D("36250"))
        self.assertEqual(len([a for a in r["new_events"] if a["kind"]=="position_drift"]),2)
    def test_accumulated_drift(self):
        s,r=m.step(self.base(),self.c,self.y(sol="97"))
        self.assertFalse(any(a["kind"]=="position_drift" for a in r["new_events"]))
        s,r=m.step(s,self.c,m.fixture(self.c,102,sol="94"))
        self.assertTrue(any(a["kind"]=="position_drift" for a in r["new_events"]))
    def test_repeat_warning_suppression(self):
        s,r=m.step(self.base(),self.c,self.y(usdc="9000"))
        self.assertTrue(any(a["kind"]=="runway_below_policy" for a in r["new_events"]))
        s,r=m.step(s,self.c,m.fixture(self.c,102,usdc="9000"))
        self.assertTrue(any(a["kind"]=="runway_below_policy" for a in r["alerts"]))
        self.assertFalse(any(a["kind"]=="runway_below_policy" for a in r["new_events"]))
    def test_recovery(self):
        s=self.base(); x=self.y(); x["prices"]["SOL"]=None
        s,r=m.step(s,self.c,x)
        s,r=m.step(s,self.c,m.fixture(self.c,102))
        self.assertTrue(any(a["kind"]=="source_recovered" for a in r["new_events"]))
        self.assertEqual(s["failures"],0)
    def test_failure_retains_history(self):
        s=self.base(); before=copy.deepcopy(s)
        new,r=m.failure(s,self.c,"TestFailure")
        self.assertEqual(s,before); self.assertEqual(new["last_good"],s["last_good"])
        self.assertEqual(r["next_seconds"],240)
    def test_demo_transitions(self):
        self.assertEqual([r["decision"] for r in m.demo()["reports"]],["BASELINE","INVESTIGATE","BACKOFF","INVESTIGATE"])
if __name__=="__main__": unittest.main()
