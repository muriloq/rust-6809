import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from ebdt_disk import disk_image,read_files
from std_disk_gate import prepare,release,READY,GO,PREFIX

class Gate(unittest.TestCase):
    def test_preserves_executable_and_basic_return_code(self):
        program=bytes(range(256))*3;basic=b'10 EXEC\r20 POKE &H3E10,66\r'
        image=disk_image([('TEST.BAS',0,255,basic),('PROGRAM.DAT',1,0,program)])
        files=read_files(prepare(image))
        self.assertEqual(files['PROGRAM.DAT']['data'],program)
        self.assertEqual(files['TEST.BAS']['data'],PREFIX+basic)

    def test_handshake_waits_before_releasing(self):
        class Remote:
            def __init__(self):self.actions=[]
            def write(self,a,b):self.actions.append(('write',a,b))
            def read(self,a,n):self.actions.append(('read',a));return b'\x5a'
            def command(self,c):self.actions.append(('command',c));return 'S05' if c=='c' else 'OK'
        remote=Remote();release(remote)
        self.assertEqual(remote.actions[0],('write',GO,b'\0'))
        self.assertLess(remote.actions.index(('read',READY)),remote.actions.index(('write',GO,b'\xa5')))

    def test_rejects_changed_launcher(self):
        with self.assertRaises(ValueError):prepare(disk_image([('TEST.BAS',0,255,b'1 END\r')]))

    def test_missing_ready_never_releases_execution(self):
        class Remote:
            writes=[]
            def write(self,a,b):self.writes.append((a,b))
            def read(self,a,n):return b'\0'
            def command(self,c):return 'S05' if c=='c' else 'OK'
        remote=Remote()
        with self.assertRaises(TimeoutError):release(remote)
        self.assertNotIn((GO,b'\xa5'),remote.writes)
