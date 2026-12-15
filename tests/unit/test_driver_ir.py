import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from driver_ir import volatile_guards

class CanaryIR(unittest.TestCase):
    def sample(self):
        return '''%buffer = alloca [4 x i8], align 1
%last = getelementptr inbounds nuw i8, ptr %buffer, i16 3
%x = load volatile i8, ptr %buffer, align 1
%y = load volatile i8, ptr %last, align 1
%z = load volatile i8, ptr inttoptr (i16 -253 to ptr), align 1
'''
    def test_guards_not_unrelated_mmio(self):
        self.assertEqual(volatile_guards(self.sample(),4,[0,3])['volatile_guard_offsets'],[0,3])
        with self.assertRaises(ValueError):volatile_guards(self.sample().replace('load volatile i8, ptr %last','load i8, ptr %last'),4,[0,3])
    def test_missing_buffer_or_offset_fails(self):
        with self.assertRaises(ValueError):volatile_guards(self.sample(),8,[0,3])
        with self.assertRaises(ValueError):volatile_guards(self.sample(),4,[0,2,3])
