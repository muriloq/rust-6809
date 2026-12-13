from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from differential import generate,render,evaluate
class GeneratorV2Tests(unittest.TestCase):
 def test_all_productions(self):
  for seed in [0,1,0x6809,0xffffffff]:
   p=generate(seed,version=2);self.assertEqual([s['op'] for s in p['steps'][:10]],list(range(10)))
   text=render(p)
   for marker in ['cross_support::combine','Choice::Add','&mut cells','read_volatile(&pointer)']:self.assertIn(marker,text)
 def test_old_grammar_preserved(self):
  p=generate(1);self.assertEqual(p['version'],1);self.assertNotIn('cross_support',render(p))
 def test_zero_rounds(self):
  self.assertEqual(evaluate(generate(0x6809,version=2),0,1,0),1)
