import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'oracles'))
from combinations import audit,expected


class CombinationOracles(unittest.TestCase):
    def test_committed_literals(self):self.assertEqual(audit(),659)
    def test_known_algorithm_and_integer_boundaries(self):
        self.assertEqual(expected('kernel_sieve',224,0,0),54<<16|6081)
        self.assertEqual(expected('arith_checked_matrix',65535,1,0),65536)
        self.assertEqual(expected('arith_checked_matrix',0,1,1),131071)
        self.assertEqual(expected('arith_checked_matrix',32767,1,9),32767)
        self.assertEqual(expected('arith_signed_division',65529,3,0),0xfffeffff)
