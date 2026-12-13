from pathlib import Path
import sys,tempfile,unittest
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from smoke import file_signature,verify_compiler_unchanged,StageFailure
class CompilerFreezeTests(unittest.TestCase):
 def test_frozen_library(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'llvm';p.write_bytes(b'a');a=SimpleNamespace(llvm_library=p,llvm_signature=file_signature(p));verify_compiler_unchanged(a)
 def test_rebuild_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'llvm';p.write_bytes(b'a');a=SimpleNamespace(llvm_library=p,llvm_signature=file_signature(p));p.write_bytes(b'bb')
   with self.assertRaises(StageFailure) as error:verify_compiler_unchanged(a)
   self.assertEqual(error.exception.status,'RUNNER_ERROR')
