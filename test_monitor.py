import os,tempfile,unittest
from datetime import datetime,timezone
from pathlib import Path
from monitor import run,snapshot,targets,observe
class MonitorTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'state.db';self.t=targets()
 def tearDown(self):self.tmp.cleanup()
 def good(self,url):
  x=next(v for v in self.t.values() if url.endswith(v['hash']));return {**x,'successful':True,'memo_type':'text'}
 def bad(self,url):return {**self.good(url),'successful':False}
 def fail(self,url):raise TimeoutError()
 def test_transitions_deduplicated_and_recovery(self):
  self.assertEqual(len(run(self.path,self.good)['new_alerts']),0)
  self.assertEqual(len(run(self.path,self.bad)['new_alerts']),2)
  self.assertEqual(len(run(self.path,self.bad)['new_alerts']),0)
  self.assertEqual(len(run(self.path,self.good)['new_alerts']),2)
  s=snapshot(self.path);self.assertEqual(len(s['alerts']),4);self.assertEqual(s['status'],'FRESH')
 def test_unavailable_not_mismatch(self):
  self.assertEqual(observe(next(iter(self.t.values())),self.fail)[0],'UNAVAILABLE')
 def test_old_check_stale(self):
  run(self.path,self.good,now='2020-01-01T00:00:00+00:00');self.assertEqual(snapshot(self.path)['status'],'STALE')
 def test_missing(self):self.assertEqual(snapshot(self.path)['status'],'NOT_STARTED')
 def test_private_permissions(self):
  run(self.path,self.good);self.assertEqual(os.stat(self.path).st_mode & 0o777,0o600)
 def test_memo_mismatch(self):
  x=self.t['controlled_payment'];self.assertEqual(observe(x,lambda _: {**self.good('x'+x['hash']),'memo':'wrong'})[0],'MISMATCH')
