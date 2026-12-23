import copy,unittest
from datetime import datetime,timezone,timedelta
from agent import digest
from review_bridge import build_bundle,verify_bundle,verify_chain,sample
CONTRACT='CCS2MKDWKVMFOBT5PFXCYF7SKG62RASLCO74WVQY6CSAFGF73RRWAENU'
RECIPIENT='GBQWKC7I4FK3AZDXPKLIC25AEZQ2ZH2FO56XVJX4SO5BYGZ5NXTUVDF3'
class ReviewBridgeTests(unittest.TestCase):
 def setUp(self):
  self.now='2026-12-23T12:00:00+00:00';self.e=sample(self.now)
 def bundle(self,e=None,**kw):
  return build_bundle(e or self.e,kw.get('now',self.now),kw.get('contract',CONTRACT),kw.get('recipient',RECIPIENT),100,kw.get('expiry',200))
 def test_integrity(self):
  b=self.bundle();self.assertEqual(verify_bundle(b),b['commitment_sha256']);self.assertEqual(b['body']['amount_stroops'],5000000)
 def test_tamper_even_rehashed(self):
  for key,val in [('amount_stroops',999),('target_network','mainnet'),('purpose','PAY'),('source_mode','STELLAR_TESTNET')]:
   b=self.bundle();b['body'][key]=val;b['commitment_sha256']=digest(b['body'])
   with self.assertRaises(ValueError):verify_bundle(b)
 def test_forged_action(self):
  b=self.bundle();b['body']['proposal']['action']='SEND';b['commitment_sha256']=digest(b['body'])
  with self.assertRaises(ValueError):verify_bundle(b)
 def test_stale(self):
  with self.assertRaises(ValueError):self.bundle(now='2026-12-23T12:03:00+00:00')
 def test_incomplete(self):
  self.e['complete']=False
  with self.assertRaises(ValueError):self.bundle()
 def test_no_anomaly(self):
  self.e['balances']['XLM']='10'
  with self.assertRaises(ValueError):self.bundle()
 def test_above_cap(self):
  self.e['balances']['XLM']='1'
  with self.assertRaises(ValueError):self.bundle()
 def test_bad_expiry(self):
  with self.assertRaises(ValueError):self.bundle(expiry=100)
 def test_bad_address(self):
  with self.assertRaises(ValueError):self.bundle(recipient='G'+'A'*55)
 def test_wrong_network(self):
  self.e['mode']='STELLAR_TESTNET'
  with self.assertRaises(ValueError):self.bundle()
 def test_chain_match_and_mismatch(self):
  b=self.bundle();c={'contract_id':CONTRACT,'recipient':RECIPIENT,'proposal_stroops':5000000,'expires':200,'evidence_digest':b['commitment_sha256']}
  self.assertTrue(verify_chain(b,c));c['proposal_stroops']=1
  with self.assertRaises(ValueError):verify_chain(b,c)
