import unittest
from model_router import answer
from agent import SentinelAgent
class RouterTests(unittest.TestCase):
 def setUp(self):
  self.a=SentinelAgent();self.a.review({'mode':'SYNTHETIC','ledger':1,'observed_at':'2026-12-23T12:00:00Z','complete':True,'balances':{},'reconciliation':{'source_complete':True}},now='2026-12-23T12:00:01Z')
 def test_valid(self):self.assertEqual(answer(self.a,'hi','fake',router=lambda *_:{'tool':'evidence'})['tool'],'evidence')
 def test_block_invalid_tool(self):self.assertEqual(answer(self.a,'hi','fake',router=lambda *_:{'tool':'send'})['routing'],'deterministic_fallback')
 def test_block_arguments(self):self.assertEqual(answer(self.a,'hi','fake',router=lambda *_:{'tool':'evidence','args':{'private_key':'x'}})['routing'],'deterministic_fallback')
 def test_no_model_on_execution(self):
  def never(*_):raise AssertionError('router called')
  self.assertEqual(answer(self.a,'transfer money','fake',router=never)['tool'],'refuse_execution')
 def test_fallback(self):
  def err(*_):raise TimeoutError()
  self.assertEqual(answer(self.a,'why?','fake',router=err)['routing'],'deterministic_fallback')
if __name__=='__main__':unittest.main()
