import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from reduce_std_differential import reduce_prefix

class PrefixReduction(unittest.TestCase):
 def test_nonmonotone_failure_remains_a_failure(self):
  seen=[]
  def fails(n):seen.append(n);return n in [32,8,3]
  best=reduce_prefix(32,fails,8)
  self.assertIn(best,[8,3]);self.assertLessEqual(len(seen),8)
 def test_passing_candidates_never_replace_original(self):
  self.assertEqual(reduce_prefix(32,lambda _:False,5),32)
