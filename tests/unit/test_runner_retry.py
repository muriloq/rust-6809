from pathlib import Path
import copy, hashlib, json, sys, tempfile, unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from report_results import select_runner_retry


class RunnerRetryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        root=Path(self.temp.name);self.original=root/'original';self.original.mkdir()
        self.retry=root/'retry';self.candidate=self.retry/'os9'/'case'/'O2';self.candidate.mkdir(parents=True)
        self.record=dict(id='case',target='os9',optimization='2',status='TIMEOUT',source_sha256='source',
                         compiler_llvm_sha256='compiler',dependency_sha256={},overflow_checks='on',host='PASS',
                         os9_profile='nitros9-l1',vectors=[dict(status='TIMEOUT',verified=False)])
        (self.original/'result.json').write_text(json.dumps(self.record))
        for p in [self.original,self.candidate]:
            (p/'vectors.json').write_text('[]')
            (p/'test.os9').write_bytes(b'code');(p/'runner.os9').write_bytes(b'runner')
        self.selected=copy.deepcopy(self.record);self.selected.update(status='PASS',vectors=[dict(status='PASS',verified=True)],
            infrastructure_retry=dict(original_result_sha256=hashlib.sha256((self.original/'result.json').read_bytes()).hexdigest(),
            binary_sha256={n:hashlib.sha256((self.original/n).read_bytes()).hexdigest() for n in ['test.os9','runner.os9']},replayed_original_vector_indices=[0]))
        (self.candidate/'vector-001').mkdir()
        (self.candidate/'vector-001'/'result.json').write_text(json.dumps(self.selected['vectors'][0]))

    def select(self):
        (self.candidate/'result.json').write_text(json.dumps(self.selected))
        return select_runner_retry(self.record,self.original,[self.retry],'os9')

    def test_identical_retry_records_original_failure(self):
        selected,folder,proof=self.select()
        self.assertEqual(selected['status'],'PASS');self.assertEqual(folder,self.candidate)
        self.assertEqual(proof[0]['previous_status'],'TIMEOUT')

    def test_semantic_failure_never_replaced(self):
        self.record['status']='WRONG_RESULT'
        selected,folder,proof=self.select()
        self.assertEqual(selected['status'],'WRONG_RESULT');self.assertEqual(proof,[])

    def test_mixed_semantic_and_runner_failure_rejected(self):
        self.record['vectors'].append(dict(status='WRONG_RESULT',verified=False))
        with self.assertRaises(AssertionError):self.select()

    def test_changed_binary_rejected(self):
        (self.candidate/'test.os9').write_bytes(b'different code')
        with self.assertRaises(AssertionError):self.select()

    def test_changed_flags_rejected(self):
        self.selected['overflow_checks']='off'
        with self.assertRaises(AssertionError):self.select()

    def test_changed_vectors_rejected(self):
        (self.candidate/'vectors.json').write_text('[1]')
        with self.assertRaises(AssertionError):self.select()

    def test_different_original_rejected(self):
        self.selected['infrastructure_retry']['original_result_sha256']='different'
        with self.assertRaises(AssertionError):self.select()

    def test_unsuccessful_retry_rejected(self):
        self.selected['status']='FAIL'
        with self.assertRaises(AssertionError):self.select()

    def test_omitted_helper_rejected(self):
        (self.original/'finish.os9').write_bytes(b'completion')
        with self.assertRaises(AssertionError):self.select()

    def test_unreplayed_failure_rejected(self):
        self.selected['infrastructure_retry']['replayed_original_vector_indices']=[]
        with self.assertRaises(AssertionError):self.select()

    def test_replay_log_mismatch_rejected(self):
        (self.candidate/'vector-001'/'result.json').write_text('{}')
        with self.assertRaises(AssertionError):self.select()


if __name__=='__main__':unittest.main()
