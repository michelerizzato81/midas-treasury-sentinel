import unittest, copy
from agent import SentinelAgent, scenario, digest
class AgentTests(unittest.TestCase):
    def setUp(self):
        self.a=SentinelAgent({'USDC:issuer':'10'})
        self.e={'mode':'SYNTHETIC','ledger':1,'observed_at':'2026-12-23T12:00:00Z','complete':True,'balances':{'USDC:issuer':'9'},'reconciliation':{'source_complete':True,'invoices':[],'alerts':[]}}
    def review(self, **kw): return self.a.review({**self.e,**kw},now='2026-12-23T12:00:01Z')
    def test_deficit(self):
        r=self.review();self.assertEqual(r['decision'],'INVESTIGATE');self.assertEqual(r['events'][0]['shortfall'],'1')
    def test_exact_threshold(self): self.assertEqual(self.review(balances={'USDC:issuer':'10'})['decision'],'WATCH')
    def test_missing_asset(self): self.assertEqual(self.review(balances={})['decision'],'ABSTAIN')
    def test_freshness(self): self.assertEqual(self.review(observed_at='2026-12-23T11:00:00Z')['decision'],'ABSTAIN')
    def test_future(self): self.assertEqual(self.review(observed_at='2026-12-24T11:00:00Z')['decision'],'ABSTAIN')
    def test_suspends_not_resolves(self):
        self.review();r=self.review(ledger=2,complete=False,balances={'USDC:issuer':'50'});self.assertEqual(r['events'][0]['state'],'SUSPENDED');self.assertEqual(r['proposals'],[])
    def test_recovers(self):
        self.review();self.review(ledger=2,complete=False);r=self.review(ledger=3);self.assertEqual(r['events'][0]['state'],'RESUMED')
    def test_resolves(self):
        self.review();r=self.review(ledger=2,balances={'USDC:issuer':'50'});self.assertEqual(r['events'][0]['state'],'RESOLVED');self.assertEqual(r['decision'],'WATCH')
    def test_regression(self): self.review(ledger=10);self.assertEqual(self.review(ledger=9)['decision'],'ABSTAIN')
    def test_watermark_survives_incomplete(self):
        self.review(ledger=1);self.review(ledger=5,complete=False)
        self.assertEqual(self.review(ledger=4)['decision'],'ABSTAIN')
    def test_conflicting_same_ledger(self): self.review();self.assertEqual(self.review(balances={'USDC:issuer':'10'})['decision'],'ABSTAIN')
    def test_chain(self):
        r=self.review();self.assertEqual(self.review(ledger=2)['previous_report_digest'],digest(r))
    def test_execution_disabled(self):
        self.review();self.assertEqual(self.a.query('send funds now')['tool'],'refuse_execution')
    def test_query_source(self):
        r=self.review();self.assertEqual(self.a.query('why?')['source_digest'],r['source_digest'])
    def test_scenario(self):
        self.assertEqual([x['decision'] for x in scenario()['reports']],['WATCH','INVESTIGATE','INVESTIGATE','ABSTAIN','ABSTAIN','INVESTIGATE','WATCH'])
    def test_same_code_wrong_issuer(self): self.assertEqual(self.review(balances={'USDC:lookalike':'999'})['decision'],'ABSTAIN')
    def test_zero(self): self.assertEqual(self.review(balances={'USDC:issuer':'0'})['events'][0]['shortfall'],'10')
    def test_mode_change(self):
        self.review();self.assertEqual(self.review(mode='STELLAR_TESTNET',ledger=2)['decision'],'ABSTAIN')
    def test_bad_number(self): self.assertEqual(self.review(balances={'USDC:issuer':'NaN'})['decision'],'ABSTAIN')
if __name__=='__main__': unittest.main()
