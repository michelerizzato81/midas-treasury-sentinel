import os,tempfile,unittest,sqlite3
from pathlib import Path
from memory import Journal
class MemoryTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)/'state.db'
  self.policy={'XLM':'10'};self.j=Journal(self.p,self.policy)
  self.e={'mode':'SYNTHETIC','ledger':1,'observed_at':'2026-12-23T12:00:00Z','complete':True,'balances':{'XLM':'5'},'reconciliation':{'source_complete':True,'invoices':[],'alerts':[]}}
  self.now='2026-12-23T12:00:01Z'
 def tearDown(self):
  try:self.j.close()
  except:pass
  self.tmp.cleanup()
 def reopen(self):
  self.j.close();self.j=Journal(self.p,self.policy)
 def test_restart(self):
  r,h=self.j.append(self.e,self.now); self.reopen()
  a,n,head=self.j.verify(h);self.assertEqual(n,1);self.assertEqual(head,h);self.assertEqual(a.last_report,r)
  nxt,_=self.j.append({**self.e,'ledger':2},self.now,h);self.assertEqual(nxt['events'][0]['state'],'PERSISTENT')
 def test_suspend_resume_restart(self):
  r,h=self.j.append(self.e,self.now);r,h=self.j.append({**self.e,'ledger':3,'complete':False},self.now,h);self.reopen()
  r,h=self.j.append({**self.e,'ledger':2},self.now,h);self.assertEqual(r['decision'],'ABSTAIN')
  r,h=self.j.append({**self.e,'ledger':4},self.now,h);self.assertEqual(r['events'][0]['state'],'RESUMED')
 def test_wrong_anchor(self):
  self.j.append(self.e,self.now)
  with self.assertRaises(ValueError):self.j.verify('bad')
 def test_tamper(self):
  self.j.append(self.e,self.now);self.j.db.execute("UPDATE journal SET head='bad'")
  with self.assertRaises(ValueError):self.j.verify()
 def test_policy_change(self):
  self.j.close()
  with self.assertRaises(ValueError):Journal(self.p,{'XLM':'11'})
 def test_rollback(self):
  self.j.append(self.e,self.now);self.j.db.execute("CREATE TRIGGER reject BEFORE INSERT ON journal BEGIN SELECT RAISE(ABORT,'failure'); END")
  with self.assertRaises(sqlite3.IntegrityError):self.j.append({**self.e,'ledger':2},self.now)
  self.assertEqual(self.j.verify()[1],1)
 def test_concurrent_stale_anchor(self):
  _,h=self.j.append(self.e,self.now);other=Journal(self.p,self.policy)
  try:
   self.j.append({**self.e,'ledger':2},self.now,h)
   with self.assertRaises(ValueError):other.append({**self.e,'ledger':3},self.now,h)
  finally:other.close()
 def test_permissions(self):self.assertEqual(self.p.stat().st_mode & 0o777,0o600)
 def test_tail_truncation_detected_by_external_anchor(self):
  _,h=self.j.append(self.e,self.now);self.j.db.execute('DELETE FROM journal')
  with self.assertRaises(ValueError):self.j.verify(h)
if __name__=='__main__':unittest.main()
