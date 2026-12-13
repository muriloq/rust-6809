"""Known binary128 encodings, independent of target execution or SoftFloat."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'f128'))
from oracle import calculate,SIGN,INF,NAN,MAX,FRAC

ONE=0x3fff<<112
TWO=0x4000<<112
THREE=TWO|(1<<111)
MIN_NORMAL=1<<112


class QuadOracleTests(unittest.TestCase):
    def test_exact_arithmetic(self):
        for op,a,b,result in [('add',ONE,ONE,TWO),('sub',THREE,ONE,TWO),
                              ('mul',ONE,THREE,THREE),('div',ONE,TWO,0x3ffe<<112)]:
            self.assertEqual(calculate(op,a,b),(result,0))

    def test_rounding_halfway_to_even(self):
        half_ulp=(16383-113)<<112
        self.assertEqual(calculate('add',ONE,half_ulp),(ONE,1))
        self.assertEqual(calculate('add',ONE+1,half_ulp),(ONE+2,1))
        self.assertEqual(calculate('add',ONE,half_ulp,3),(ONE+1,1))
        self.assertEqual(calculate('add',SIGN|ONE,SIGN|half_ulp,2),(SIGN|ONE+1,1))

    def test_product_low_bits_affect_halfway_rounding(self):
        below_one=(0x3ffe<<112)|FRAC
        self.assertEqual(calculate('mul',ONE+1,below_one),(ONE,1))
        self.assertEqual(calculate('mul',ONE+1,ONE+1),(ONE+2,1))

    def test_exact_subnormals_and_boundary_carry(self):
        self.assertEqual(calculate('mul',1,ONE),(1,0))
        self.assertEqual(calculate('add',FRAC,1),(MIN_NORMAL,0))
        self.assertEqual(calculate('sub',MIN_NORMAL,1),(FRAC,0))

    def test_underflow_half_min_subnormal(self):
        self.assertEqual(calculate('div',1,TWO),(0,3))
        self.assertEqual(calculate('div',1,TWO,3),(1,3))
        self.assertEqual(calculate('div',SIGN|1,TWO,2),(SIGN|1,3))

    def test_tininess_after_precision_rounding_can_return_min_normal(self):
        # Found by independent SoftFloat and GCC comparisons: checking only
        # the final exponent field would incorrectly omit underflow here.
        self.assertEqual(calculate('div',MIN_NORMAL,ONE+1,3),(MIN_NORMAL,3))

    def test_overflow_rounding_and_sign(self):
        self.assertEqual(calculate('mul',MAX,TWO),(INF,5))
        self.assertEqual(calculate('mul',MAX,TWO,1),(MAX,5))
        self.assertEqual(calculate('mul',SIGN|MAX,TWO,2),(SIGN|INF,5))
        self.assertEqual(calculate('mul',SIGN|MAX,TWO,3),(SIGN|MAX,5))

    def test_signed_zero_and_cancellation(self):
        self.assertEqual(calculate('add',SIGN,SIGN),(SIGN,0))
        self.assertEqual(calculate('add',0,SIGN),(0,0))
        self.assertEqual(calculate('sub',ONE,ONE),(0,0))
        self.assertEqual(calculate('sub',ONE,ONE,2),(SIGN,0))
        self.assertEqual(calculate('mul',SIGN,THREE),(SIGN,0))

    def test_infinities_and_division_exceptions(self):
        self.assertEqual(calculate('div',ONE,0),(INF,8))
        self.assertEqual(calculate('div',SIGN|ONE,0),(SIGN|INF,8))
        self.assertEqual(calculate('div',0,0),(NAN,16))
        self.assertEqual(calculate('div',INF,INF),(NAN,16))
        self.assertEqual(calculate('mul',0,INF),(NAN,16))
        self.assertEqual(calculate('sub',INF,INF),(NAN,16))
        self.assertEqual(calculate('div',INF,0),(INF,0))

    def test_nan_policy_and_signaling_invalid(self):
        for op in ['add','sub','mul','div']:
            self.assertEqual(calculate(op,NAN,ONE),(NAN,0))
            self.assertEqual(calculate(op,ONE,INF|1),(NAN,16))

    def test_nonterminating_division(self):
        down=(0x3ffd<<112)|int('5'*28,16)
        self.assertEqual(calculate('div',ONE,THREE),(down,1))
        self.assertEqual(calculate('div',ONE,THREE,3),(down+1,1))
