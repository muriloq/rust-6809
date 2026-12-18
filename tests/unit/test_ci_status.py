import json,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
import ci
class CIStatus(unittest.TestCase):
 def run_quick(self,fail):
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp)/'evidence';seen=[]
   def command(*args,**kwargs):
    data=json.loads((out/'summary.json').read_text());seen.append(data['status'])
    self.assertEqual(data['status'],'RUNNING');self.assertEqual(data['stages'][-1]['status'],'RUNNING')
    return SimpleNamespace(returncode=1 if fail and len(seen)==2 else 0)
   with patch('campaign.inputs',return_value={'test':'fixed'}),patch.object(sys,'argv',['ci.py','quick','--output',str(out)]),patch('ci.subprocess.run',side_effect=command):
    code=ci.main()
   final=json.loads((out/'summary.json').read_text());self.assertEqual([r['name']for r in final['stages']],['unit','arena','libraries-host'])
   return code,final
 def test_pass_only_after_all_stages_finish(self):
  code,final=self.run_quick(False);self.assertEqual(code,0);self.assertEqual(final['status'],'PASS')
 def test_failure_is_retained_in_final_summary(self):
  code,final=self.run_quick(True);self.assertEqual(code,1);self.assertEqual(final['status'],'FAIL');self.assertEqual(final['stages'][1]['returncode'],1);self.assertEqual(final['stages'][-1]['status'],'PASS')
