"""Exercise the actual native helper against deliberately different kernels."""
from pathlib import Path
import subprocess,tempfile,unittest
ROOT=Path(__file__).resolve().parents[2]
class PermissionCompatibility(unittest.TestCase):
 def test_native_readback_fallback_and_error_preservation(self):
  with tempfile.TemporaryDirectory()as folder:
   out=Path(folder)/'permissions'
   subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror',str(ROOT/'tests/compiler/os9-permissions.c'),'-o',str(out)],check=True,capture_output=True)
   subprocess.run([str(out)],check=True,timeout=10)
