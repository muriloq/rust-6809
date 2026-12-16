import json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from test_no_std import audit_smoke,qualified_vectors,collector_update_allowed
class GateCoverageTests(unittest.TestCase):
    def test_empty_success_summary_does_not_pass(self):
        with tempfile.TemporaryDirectory()as d:
            p=Path(d);m=p/'cases.json';m.write_text(json.dumps([dict(id='runtime_case',vectors=[dict(input=[0,0,0],expected=1)])]))
            (p/'decb-summary.json').write_text('[]')
            with self.assertRaisesRegex(ValueError,'incomplete case coverage'):audit_smoke(p,m,None,'hdbdos')
    def test_one_optimization_missing_is_not_a_pass(self):
        with tempfile.TemporaryDirectory()as d:
            p=Path(d);m=p/'cases.json';m.write_text(json.dumps([dict(id='runtime_case',vectors=[dict(input=[0,0,0],expected=1)])]))
            (p/'decb-summary.json').write_text(json.dumps([dict(id='runtime_case',optimization='2',status='PASS')]))
            with self.assertRaisesRegex(ValueError,'incomplete case coverage'):audit_smoke(p,m,None,'hdbdos')

    def test_relocation_replays_apply_only_to_os9(self):
        vectors=[dict(input=[1,2,3],expected=4),dict(input=[5,6,7],expected=8)]
        spec=dict(vectors=vectors,os9_relocation=True)
        self.assertEqual(qualified_vectors(spec,'decb'),vectors)
        self.assertEqual(qualified_vectors(spec,'os9'),vectors+vectors)
        self.assertEqual(spec['vectors'],vectors)
    def test_target_vector_override_keeps_its_own_oracle(self):
        vectors=[dict(input=[1,2,3],expected=4)]
        target=[dict(input=[1,2,3],expected=16)]
        spec=dict(vectors=vectors,target_vectors=target,os9_relocation=True)
        self.assertEqual(qualified_vectors(spec,'decb'),target)
        self.assertEqual(qualified_vectors(spec,'os9'),target+target)

    def test_audit_update_cannot_accept_runtime_or_compiler_drift(self):
        for name in ['runtime/services.c','tools/patch_llvm.py','build/llvm/lib/libLLVM.so.24.0git','tests/cases/combo.rs']:
            self.assertFalse(collector_update_allowed(name,{}))
    def test_new_checker_tracking_does_not_authorize_changed_old_fixtures(self):
        name='tests/compiler/branch.mir'
        self.assertTrue(collector_update_allowed(name,{}))
        self.assertFalse(collector_update_allowed(name,{name:'old digest'}))
