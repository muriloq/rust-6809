import json
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from report_results import select_evidence,check_vectors


class EvidenceSelectionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.base=self.root/'base';self.base.mkdir()
        self.case=dict(id='abi',vectors=[dict(input=[255,1,0],expected=42)],native_codegen='patched-llvm')
        self.failed=dict(id='abi',optimization='2',source_sha256='current',status='WRONG_RESULT')
        self.overlay=self.root/'rerun'
        self.candidate=self.overlay/'rom/abi/O2';self.candidate.mkdir(parents=True)
        (self.candidate/'result.json').write_text(json.dumps(dict(self.failed,status='PASS')))
        (self.candidate/'vectors.json').write_text(json.dumps(self.case))

    def select(self):
        return select_evidence(self.failed,self.base,self.case,'current',[self.overlay],'rom')

    def test_passing_rerun_cannot_hide_current_failure(self):
        (self.base/'vectors.json').write_text(json.dumps(self.case))
        selected,folder,replacements=self.select()
        self.assertEqual(selected['status'],'WRONG_RESULT')
        self.assertEqual(folder,self.base)
        self.assertEqual(replacements,[])

    def test_codegen_change_is_explicit_and_keeps_failed_history(self):
        previous=dict(self.case);previous.pop('native_codegen')
        (self.base/'vectors.json').write_text(json.dumps(previous))
        selected,folder,replacements=self.select()
        self.assertEqual(selected['status'],'PASS')
        self.assertEqual(folder,self.candidate)
        self.assertEqual(replacements[0]['previous_status'],'WRONG_RESULT')
        self.assertEqual(replacements[0]['reasons'],['stale case configuration'])
        self.assertEqual(replacements[0]['selected_native_codegen'],'patched-llvm')

    def test_stale_source_can_be_replaced(self):
        self.failed['source_sha256']='old'
        (self.base/'vectors.json').write_text(json.dumps(self.case))
        selected,_,replacements=self.select()
        self.assertEqual(selected['source_sha256'],'current')
        self.assertEqual(replacements[0]['reasons'],['stale source'])

    def test_different_case_cannot_supply_a_passing_result(self):
        (self.candidate/'result.json').write_text(json.dumps(dict(self.failed,id='different',status='PASS')))
        with self.assertRaisesRegex(AssertionError,'identity mismatch'):self.select()

    def test_runtime_fix_requires_changed_dependency_and_preserves_failure(self):
        (self.base/'vectors.json').write_text(json.dumps(self.case))
        source=self.root/'arena.rs';source.write_bytes(b'fixed runtime')
        self.failed['dependency_sha256']={'arena.rs':hashlib.sha256(b'old runtime').hexdigest()}
        replacement=dict(self.failed,status='PASS',dependency_sha256={'arena.rs':hashlib.sha256(source.read_bytes()).hexdigest()})
        (self.candidate/'result.json').write_text(json.dumps(replacement))
        with patch('report_results.ROOT',self.root):selected,folder,replacements=self.select()
        self.assertEqual(selected['status'],'PASS')
        self.assertEqual(replacements[0]['previous_status'],'WRONG_RESULT')
        self.assertEqual(replacements[0]['reasons'],['stale dependency: arena.rs'])

    def test_unchanged_dependency_cannot_hide_wrong_result(self):
        (self.base/'vectors.json').write_text(json.dumps(self.case))
        source=self.root/'arena.rs';source.write_bytes(b'unchanged runtime')
        self.failed['dependency_sha256']={'arena.rs':hashlib.sha256(source.read_bytes()).hexdigest()}
        with patch('report_results.ROOT',self.root):selected,_,replacements=self.select()
        self.assertEqual(selected['status'],'WRONG_RESULT');self.assertEqual(replacements,[])

    def test_explicit_refresh_of_pass_cannot_hide_new_failure(self):
        (self.base/'vectors.json').write_text(json.dumps(self.case))
        self.failed['status']='PASS'
        (self.candidate/'result.json').write_text(json.dumps(dict(self.failed,status='WRONG_RESULT')))
        selected,_,replacements=self.select()
        self.assertEqual(selected['status'],'WRONG_RESULT')
        self.assertEqual(replacements[0]['reasons'],['explicit refresh of previous PASS'])


class VectorEvidenceTests(unittest.TestCase):
    def test_pass_tag_cannot_hide_wrong_input_or_output(self):
        vector=dict(input=[255,1,0],expected=256)
        valid=dict(vector,actual=256,status='PASS',verified=True)
        check_vectors([valid],[vector])
        for corrupted in [dict(valid,input=[0,0,0]),dict(valid,actual=0),dict(valid,expected=0)]:
            with self.subTest(corrupted=corrupted),self.assertRaises(ValueError):
                check_vectors([corrupted],[vector])

    def test_generic_trap_does_not_satisfy_expected_rust_panic(self):
        vector=dict(input=[9,0,0],expected=None,expected_status='PANIC_OR_TRAP')
        trap=dict(vector,status='PANIC_OR_TRAP',verified=True)
        with self.assertRaisesRegex(ValueError,'Rust panic handler'):check_vectors([trap],[vector])
        check_vectors([dict(trap,panic_handler_reached=True)],[vector])
