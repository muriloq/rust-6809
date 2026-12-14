import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from test_std_os9 import validate


class Oracle(unittest.TestCase):
    def sample(self):
        return dict(output=b'PASS\r',errors=b'ERR\r',status=b'EXIT\0\0',done=b'DONE \r',data=b'\x4b\0\xff')

    def vector(self):
        return dict(expected_exit=0,target_output_contains=['PASS'],stderr_contains=['ERR'],expected_files={'data':'4b00ff'})

    def test_complete(self):
        self.assertTrue(validate(self.sample(),self.vector())['verified'])

    def test_missing_completion(self):
        files=self.sample();files['done']=b''
        with self.assertRaises(TimeoutError):validate(files,self.vector())

    def test_wrong_exit_and_suppressed_output(self):
        files=self.sample();files['status']=b'EXIT\0e'
        self.assertEqual(validate(files,self.vector())['status'],'PANIC_OR_TRAP')
        files=self.sample();files['output']=b''
        self.assertEqual(validate(files,self.vector())['status'],'WRONG_RESULT')

    def test_every_byte_and_missing_empty_file(self):
        files=self.sample();files['data']=b'\x4b\0\xfe'
        self.assertEqual(validate(files,self.vector())['wrong_files'],['data'])
        v=self.vector();v['expected_files']={'absent':''}
        self.assertEqual(validate(files,v)['wrong_files'],['absent'])

    def test_expected_panic_needs_message(self):
        files=self.sample();files['status']=b'EXIT\0e'
        v=self.vector();v['expected_exit']=101
        self.assertTrue(validate(files,v)['verified'])
        files['errors']=b''
        self.assertFalse(validate(files,v)['verified'])

    def test_adapter_error_is_not_an_application_panic(self):
        files=self.sample();files['status']=b'EXIT\0g'
        self.assertEqual(validate(files,self.vector())['status'],'RUNNER_ERROR')
