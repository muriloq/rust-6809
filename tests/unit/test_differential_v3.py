import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from differential import generate,render,evaluate

class GeneratorV3Tests(unittest.TestCase):
    def test_all_productions_and_runtime_alignment(self):
        for seed in [0,1,0x6809,0xffffffff]:
            p=generate(seed,version=3)
            self.assertEqual([s['op']for s in p['steps']],list(range(12)))
            text=render(p)
            for marker in ['repr(align(16))','aligned_mix(x,y,expected,&actual)','packet_step(Packet','read_volatile(&pointer)','cross_support::combine']:
                self.assertIn(marker,text)
    def test_independent_pointer_and_packet_oracles(self):
        p=dict(version=3,seed=0,steps=[dict(op=10,k=1,imm=5)])
        self.assertEqual(evaluate(p,3,3,1),0x00060003)
        self.assertEqual(evaluate(p,1,2,1),0xfffd0000)
        p['steps'][0]['op']=11
        self.assertEqual(evaluate(p,1,2,1),0x00010004)
    def test_previous_grammars_do_not_gain_new_helpers(self):
        for version in [1,2]:
            text=render(generate(1,version=version))
            self.assertNotIn('aligned_mix',text)
            self.assertNotIn('packet_step',text)
