import json,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
import qualify_release
class ReleaseStatus(unittest.TestCase):
 def exercise(self,failure=0):
  with tempfile.TemporaryDirectory()as directory:
   root=Path(directory);(root/'VERSION').write_text('0.1.0-alpha.1');compiler=root/'build/rust/host/stage1/bin/rustc';compiler.parent.mkdir(parents=True);compiler.write_bytes(b'compiler')
   out=root/'release';seen=[]
   def run(command,**kwargs):
    number=len(seen)+1
    if number>1:self.assertEqual(json.loads((out/'summary.json').read_text())['status'],'RUNNING')
    seen.append(command)
    if number==1:
     (out/'ci').mkdir();(out/'ci/summary.json').write_text('{"status":"PASS"}')
    if number==2:
     (out/'artifacts').mkdir();(out/'artifacts/SDK-linux-x86_64.tar.gz').write_bytes(b'candidate');(out/'artifacts/manifest.json').write_text('{"artifacts":{}}')
    return SimpleNamespace(returncode=int(number==failure))
   with patch('campaign.inputs',return_value={'test':'fixed'}),patch.object(qualify_release,'ROOT',root),patch.object(qualify_release,'identity',return_value='abc'),patch.object(qualify_release.subprocess,'run',side_effect=run),patch.object(sys,'argv',['qualify_release.py','--output',str(out)]):code=qualify_release.main()
   self.assertEqual((out/'artifacts/release-ready.json').exists(),failure==0)
   self.assertEqual(code,0 if failure==0 else 1)
 def test_pass_after_sdk_execution(self):self.exercise()
 def test_ci_failure_blocks_packaging(self):self.exercise(1)
 def test_packaging_failure_blocks_promotion(self):self.exercise(2)
 def test_sdk_failure_blocks_promotion(self):self.exercise(3)
