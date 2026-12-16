import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from core_alloc_inventory import classify, expected_probe_status

class QualificationTests(unittest.TestCase):
    def test_declaration_is_not_execution(self):
        r=classify({'path':'alloc::vec::Vec::push'}, {})
        self.assertEqual(r['api_status'],'DECLARED')
        self.assertEqual(r['execution_status'],'NOT_QUALIFIED')
    def test_no_family_wide_inference(self):
        q={'alloc::vec::Vec::new':[{'id':'small_case'}]}
        self.assertEqual(classify({'path':'alloc::vec::Vec::new'},q)['execution_status'],'BOUNDED_CASES_EXECUTED')
        self.assertEqual(classify({'path':'alloc::vec::Vec::push'},q)['execution_status'],'NOT_QUALIFIED')
    def test_atomic_probe_expectation_is_target_specific(self):
        spec={'expect':'UNSUPPORTED','expect_by_target':{'decb':'COMPILED','os9':'UNSUPPORTED'}}
        self.assertEqual(expected_probe_status(spec,'decb'),'COMPILED')
        self.assertEqual(expected_probe_status(spec,'os9'),'UNSUPPORTED')
