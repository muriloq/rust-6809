import random,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from div10_vectors import digit,vectors,render

class Division(unittest.TestCase):
 def test_exhaustive_radix_step(self):
  for n in range(2560):
   q,r=digit(n);self.assertEqual((q,r),divmod(n,10));self.assertTrue(0<=q<=255 and 0<=r<10)
 def test_inductive_full_width(self):
  for n,_,_ in vectors():
   q=r=0
   for byte in n.to_bytes(8,'big'):
    nextq,r=digit(256*r+byte);q=256*q+nextq
   self.assertEqual((q,r),divmod(n,10))
 def test_fixture_matches_independent_oracle(self):
  root=Path(__file__).resolve().parents[2]
  self.assertEqual((root/'tests/std/arith_u64_div10.rs').read_text(),render())
