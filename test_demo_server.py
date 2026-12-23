import json, threading, unittest, urllib.request, urllib.error
from http.server import ThreadingHTTPServer
from unittest.mock import patch
import demo_server as d
class DemoServerTests(unittest.TestCase):
 def setUp(self):
  self.s=ThreadingHTTPServer(('127.0.0.1',0),d.Handler);self.t=threading.Thread(target=self.s.serve_forever,daemon=True);self.t.start();self.url='http://127.0.0.1:'+str(self.s.server_port)
 def tearDown(self):
  self.s.shutdown();self.s.server_close();self.t.join()
 def test_health(self):
  with urllib.request.urlopen(self.url+'/health') as r:self.assertEqual(json.load(r)['version'],'0.9')
 def test_index(self):
  with urllib.request.urlopen(self.url) as r:self.assertIn(b'Controlled Stellar payment',r.read())
 def test_no_file_serving(self):
  for p in ['/memory.py','/../state.db','/CONTROLLED_TESTNET.json','/api/payment?url=evil']:
   with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(self.url+p)
   self.assertEqual(e.exception.code,404)
 def test_payment_endpoint(self):
  with patch.object(d,'check',return_value={'verified':True,'ledger':123}):
   with urllib.request.urlopen(self.url+'/api/payment') as r:self.assertTrue(json.load(r)['verified'])

 def test_monitor_endpoint(self):
  with patch.object(d,'snapshot',return_value={'status':'FRESH','current':[],'alerts':[]}):
   with urllib.request.urlopen(self.url+'/api/monitor') as r:self.assertEqual(json.load(r)['status'],'FRESH')

 def test_portfolio_endpoint(self):
  with patch.object(d,'portfolio_snapshot',return_value={'status':'FRESH'}):
   with urllib.request.urlopen(self.url+'/api/portfolio') as r:self.assertEqual(json.load(r)['status'],'FRESH')
 def test_no_portfolio_query(self):
  with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(self.url+'/api/portfolio?address=evil')
  self.assertEqual(e.exception.code,404)

 def test_jury(self):
  with urllib.request.urlopen(self.url+'/jury') as r:self.assertIn(b'AI can advise.',r.read())

 def test_wallet_guide(self):
  with urllib.request.urlopen(self.url+'/wallet') as r:self.assertIn(b'Configura il tuo wallet',r.read())
 def test_benchmark(self):
  with urllib.request.urlopen(self.url+'/benchmark') as r:self.assertIn(b'Independent model benchmark',r.read())
