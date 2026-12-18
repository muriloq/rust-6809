"""Reauditing compiler evidence must still run every integration gate."""
import json,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
import ci
class ReauditIntegration(unittest.TestCase):
 def exercise(self,fail=False):
  with tempfile.TemporaryDirectory()as tmp:
   out=Path(tmp)/'new';previous=Path(tmp)/'previous';commands=[]
   def run(command,**kwargs):
    commands.append(command)
    is_reaudit='audit'in command and 'tools/ci.py'in command
    return SimpleNamespace(returncode=int(fail and is_reaudit))
   with patch('campaign.inputs',return_value={'source':'fixed'}),patch('campaign.subprocess.run',side_effect=run),patch.object(sys,'argv',['ci.py','full','--campaign',str(previous),'--output',str(out)]):code=ci.main()
   return code,json.loads((out/'summary.json').read_text()),commands
 def test_reaudit_is_followed_by_fresh_integration_gates(self):
  code,report,commands=self.exercise()
  self.assertEqual(code,0)
  self.assertEqual([s['name']for s in report['stages']],['unit','arena','qualification-reaudit','std-contracts','std-api','stdin','firmware-drivers','all-ram','libraries','library-docs'])
  command=commands[2];self.assertIn('audit',command);self.assertIn('--campaign',command)
  self.assertNotIn('tools/qualify_std_release.py',[a for cmd in commands for a in cmd])
 def test_failed_reaudit_blocks_integrations(self):
  code,report,_=self.exercise(True)
  self.assertEqual(code,1);self.assertEqual(report['status'],'FAIL')
  self.assertEqual(report['stages'][-1]['name'],'qualification-reaudit')
