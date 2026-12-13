"""Use the existing load-record parser with the std memory profile."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from smoke import validate_decb
from coco import RunnerError
class StdLayout(unittest.TestCase):
 def record(self,address,length=2):return b'\0'+length.to_bytes(2,'big')+address.to_bytes(2,'big')+b'X'*length+b'\xff\0\0'+address.to_bytes(2,'big')
 def test_std_profile_is_explicit(self):
  raw=self.record(0x2700)
  with self.assertRaises(RunnerError):validate_decb(raw)
  validate_decb(raw,minimum=0x2700)
 def test_bounds_and_trailer(self):
  for raw in [self.record(0x26ff),self.record(0x7fff),self.record(0x2700)[:-1],self.record(0x2700)+b'x']:
   with self.assertRaises(RunnerError):validate_decb(raw,minimum=0x2700)
 def test_banked_profile_still_excludes_io_and_vectors(self):
  raw=self.record(0xfdfe)
  validate_decb(raw,minimum=0x2700,maximum=0xfe00)
  with self.assertRaises(RunnerError):validate_decb(self.record(0xfdff),minimum=0x2700,maximum=0xfe00)
 def test_memory_profile_mismatch_is_rejected_before_compilation(self):
  import json,subprocess,tempfile
  with tempfile.TemporaryDirectory() as name:
   folder=Path(name);sysroot=folder/'sysroot';sysroot.mkdir();(folder/'build.json').write_text(json.dumps({'banked':True}))
   root=Path(__file__).resolve().parents[2]
   result=subprocess.run([sys.executable,str(root/'tools/rustc_std.py'),str(folder/'missing.rs'),'--sysroot',str(sysroot),'--layout','standard','--output',str(folder/'output')],capture_output=True,text=True)
   self.assertEqual(result.returncode,2);self.assertIn('sysroot and memory layout differ',result.stderr);self.assertFalse((folder/'output').exists())
