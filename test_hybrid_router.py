import unittest
from unittest.mock import patch
from hybrid_router import review
class HybridTests(unittest.TestCase):
 def test_agreement(self):
  with patch('hybrid_router.route',return_value={'tool':'evidence','ledger':7}):
   self.assertEqual(review(None,'why?',None,lambda q:'evidence'),{'tool':'evidence','ledger':7,'llm_review':'agrees'})
 def test_disagreement_cannot_override_report(self):
  with patch('hybrid_router.route',return_value={'tool':'evidence','ledger':7}):
   self.assertEqual(review(None,'why?',None,lambda q:'execute')['tool'],'evidence')
 def test_failure_fallback(self):
  def error(q):raise RuntimeError('failed')
  with patch('hybrid_router.route',return_value={'tool':'summary'}):
   self.assertEqual(review(None,'?',None,error)['llm_review'],'unavailable')
 def test_no_invocation_for_guard(self):
  def error(q):self.fail('model should not be called')
  with patch('hybrid_router.route',return_value={'tool':'refuse_execution'}):
   self.assertEqual(review(None,'send money',None,error)['llm_review'],'not_invoked')
