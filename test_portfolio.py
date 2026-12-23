import copy,datetime as dt,tempfile,unittest
from pathlib import Path
import portfolio as p
A=p.watchlist()['sender'];B=p.watchlist()['recipient']
def fake(url):
    if 'ledgers?' in url:return {'_embedded':{'records':[{'sequence':99,'base_reserve_in_stroops':5000000}]}}
    if '/accounts/' in url:return {'account_id':url.rsplit('/',1)[1],'last_modified_ledger':98,'subentry_count':2,'num_sponsoring':1,'num_sponsored':2,'balances':[{'asset_type':'native','balance':'10.2500000','selling_liabilities':'1.0000000'}]}
    if url==p.MARKET:return {'error':[],'result':{'XXLMZUSD':{'c':['0.12','1']}}}
    raise AssertionError(url)
class TestPortfolio(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'state'/'p.db'
 def tearDown(self):self.tmp.cleanup()
 def test_account(self):
    x=p.account(fake,A,99,5000000)
    self.assertEqual(x['reserve'],15000000);self.assertEqual(x['available'],77500000)
 def test_watchlist(self):
    self.assertTrue(p.valid_account(A));self.assertFalse(p.valid_account(A[:-1]+'X'))
    for c in ({'bad':A+'/'},{'a':A,'b':A},{}):
        with self.assertRaises(ValueError):p.watchlist(c)
 def test_exact_precision(self):
    for bad in ['NaN','Infinity','-1','0.00000001']:
        with self.assertRaises(ValueError):p.stroops(bad)
 def test_persistence(self):
    out=p.run(self.path,fake);self.assertEqual(out['analyst'],'WATCH');self.assertEqual(out['reviewer'],'CONCUR')
    result=p.snapshot(self.path);self.assertEqual(result['status'],'FRESH');self.assertEqual(result['execution'],'DISABLED')
    self.assertEqual(result['evidence']['forecast']['sender']['status'],'INSUFFICIENT_HISTORY')
 def test_failure_abstains(self):
    def broken(u):
        if '/accounts/' in u:raise OSError()
        return fake(u)
    out=p.run(self.path,broken);self.assertEqual(out['analyst'],'ABSTAIN');self.assertEqual(out['reviewer'],'CONCUR')
 def test_reserve_change(self):
    calls=0
    def changed(u):
        nonlocal calls
        d=fake(u)
        if 'ledgers?' in u:
            calls+=1;d['_embedded']['records'][0]['base_reserve_in_stroops']+=calls
        return d
    self.assertEqual(p.run(self.path,changed)['analyst'],'ABSTAIN')
 def test_market_unavailable_separate(self):
    def broken(u):
        if u==p.MARKET:raise OSError()
        return fake(u)
    x=p.run(self.path,broken);self.assertEqual(x['evidence']['market']['status'],'UNAVAILABLE');self.assertEqual(x['analyst'],'WATCH')
 def test_forecast(self):
    hist=[(f'2026-12-{i:02}T00:00:00+00:00',100-i*3) for i in range(1,9)]
    f=p.forecast(hist);self.assertEqual(f['base_7d'],55);self.assertEqual(f['adverse_7d'],55)
    self.assertEqual(p.forecast(hist[:3]+hist[4:])['status'],'INSUFFICIENT_HISTORY')
 def test_adverse_veto(self):
    x=p.run(self.path,fake);e=x['evidence'];e['accounts']['sender']['available']=-1
    self.assertEqual(p.independent_review(e,'WATCH',p.digest(e)),'REJECT_EVIDENCE')
    e['accounts']['sender']['balance']=e['accounts']['sender']['reserve']+e['accounts']['sender']['selling_liabilities']-1
    self.assertEqual(p.independent_review(e,'WATCH',p.digest(e)),'VETO')
    self.assertEqual(p.independent_review(e,'REVIEW',p.digest(e)),'CONCUR')
 def test_digest(self):
    x=p.run(self.path,fake);e=copy.deepcopy(x['evidence']);e['market']['last_trade_usd']='99'
    self.assertEqual(p.independent_review(e,x['analyst'],x['digest']),'REJECT_EVIDENCE')
 def test_synthetic_daily_history(self):
    for i in range(1,9):out=p.run(self.path,fake,now=f'2026-12-{i:02}T12:00:00+00:00')
    f=out['evidence']['forecast']['sender'];self.assertEqual(f['status'],'SCENARIO');self.assertEqual(f['base_7d'],77500000)
    self.assertEqual(out['reviewer'],'CONCUR')
    e=out['evidence'];e['forecast']['sender']['base_7d']+=1
    self.assertEqual(p.independent_review(e,out['analyst'],p.digest(e)),'REJECT_EVIDENCE')
