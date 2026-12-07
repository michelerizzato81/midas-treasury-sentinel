import unittest
from decimal import Decimal
import portfolio as p
import agent_trace as a

class Tests(unittest.TestCase):
 def test_demo_decisions_and_backoff(self):
  r=a.demo()
  self.assertEqual([x['decision'] for x in r['observations']],['BASELINE','INVESTIGATE','WATCH','BACKOFF','BACKOFF','INVESTIGATE','WATCH'])
  self.assertTrue(r['simulated_waits'])
  self.assertTrue(r['all_grounded_tools_verified'])
  self.assertTrue(r['all_failure_states_preserved'])
  self.assertIn('source_recovered',r['observations'][5]['new_event_kinds'])
  self.assertGreater(r['observations'][4]['next_seconds'],r['observations'][3]['next_seconds'])
 def test_wrong_mode_fails_closed(self):
  c=p.demo_config()
  r=a.run_cycles(c,lambda _:p.fixture(c),1,mode='live')
  self.assertEqual(r['observations'][0]['decision'],'BACKOFF')
  self.assertTrue(r['observations'][0]['state_preserved_on_failure'])
 def test_scope_and_minimum_slot(self):
  c=p.demo_config(); calls=[]
  def fetch(url,payload):calls.append(payload);return {'jsonrpc':'2.0','id':1,'result':{}}
  rpc=a.make_rpc(c,fetch)
  params=[[x['address'] for x in c['accounts']],{'encoding':'jsonParsed','commitment':'finalized','minContextSlot':100}]
  body={'jsonrpc':'2.0','id':1,'method':'getMultipleAccounts','params':params}
  rpc('https://api.mainnet-beta.solana.com',body)
  self.assertEqual(calls,[body])
  for bad in [{**body,'method':'sendTransaction'},{**body,'id':True},{**body,'params':[[],params[1]]},{**body,'params':[params[0],{'commitment':'processed','encoding':'jsonParsed'}]}]:
   with self.assertRaises(ValueError):rpc('https://api.mainnet-beta.solana.com',bad)
  self.assertEqual(len(calls),1)
 def test_unsupported_gateway_mode(self):
  class Client:mode='synthetic'
  with self.assertRaises(ValueError):a.gateway_source(p.demo_config(),Client())
 def test_live_limit(self):
  with self.assertRaises(ValueError):a.run_cycles(p.demo_config(),lambda _:None,4,mode='live')
 def test_slot_regression_preserves_state(self):
  c=p.demo_config();seq=iter([p.fixture(c,101),p.fixture(c,100)])
  r=a.run_cycles(c,lambda _:next(seq),2,mode='synthetic',wait=lambda _:None)
  self.assertEqual(r['observations'][1]['decision'],'BACKOFF')
  self.assertTrue(r['observations'][1]['state_preserved_on_failure'])
