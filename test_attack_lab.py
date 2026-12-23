import unittest
from attack_lab import run
class AttackLabTests(unittest.TestCase):
 def test_matrix(self):
  result=run()
  self.assertGreaterEqual(result['total'],20)
  self.assertEqual(result['passed'],result['total'],result)
