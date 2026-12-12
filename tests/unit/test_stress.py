import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "oracles"))
from stress import audit
from stress_checks import indexed_loads
from smoke import validate_guards
from coco import RunnerError


class StressCoverageTests(unittest.TestCase):
    def test_committed_vector_literals_match_independent_integer_oracles(self):
        self.assertEqual(audit(), 229)

    def test_indexed_boundaries_decode_actual_6809_postbytes(self):
        dump = '''
  0: e6 0f       ldb $f,x
  2: e6 a8 10    ldb $10,y
  5: e6 c8 7f    ldb $7f,u
  8: e6 e9 00 80 ldb $80,s
  c: e6 10       ldb -$10,x
  e: e6 a8 ef    ldb -$11,y
 11: e6 c8 80    ldb -$80,u
 14: e6 e9 ff 7f ldb -$81,s
'''
        self.assertEqual(indexed_loads(dump), {(15, 5), (16, 8), (127, 8), (128, 16),
                                              (-16, 5), (-17, 8), (-128, 8), (-129, 16)})

    def test_result_canary_failure_cannot_be_a_pass(self):
        validate_guards(b'\xa5' * 16, b'\x5a' * 16)
        for before, after in [(b'\xa5' * 15, b'\x5a' * 16),
                              (b'\xa5' * 16, b'\x5a' * 15 + b'\x00')]:
            with self.assertRaises(RunnerError):
                validate_guards(before, after)
