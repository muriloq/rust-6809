from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from test_f128 import failure_status
from smoke import StageFailure
class QuadStatusTests(unittest.TestCase):
 def test_compile_and_link_stages_remain_distinct(self):
  for status in ['COMPILE_FAIL','ASSEMBLE_OR_LINK_FAIL','PANIC_OR_TRAP','UNSUPPORTED']:
   self.assertEqual(failure_status(StageFailure(status,'diagnostic')),status)
 def test_wrong_value_is_not_a_runner_failure(self):
  self.assertEqual(failure_status(AssertionError('binary128 result/flags mismatch')),'WRONG_RESULT')
 def test_timeout(self):self.assertEqual(failure_status(TimeoutError()),'TIMEOUT')
 def test_missing_coverage_is_not_a_pass(self):
  self.assertEqual(failure_status(AssertionError('hardware MUL was not executed')),'RUNNER_ERROR')
