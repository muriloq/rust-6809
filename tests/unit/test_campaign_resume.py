"""Qualification resumes verified bytes, never inferred success."""
import json,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from campaign import Journal
class CampaignResume(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.out=Path(self.temp.name)/'campaign';self.dest=self.out/'product'
  self.fingerprint=patch('campaign.inputs',return_value={'source':'fixed'});self.fingerprint.start();self.addCleanup(self.fingerprint.stop)
  self.command=['test-product','--output',str(self.dest)];self.calls=0
 def run_command(self,*args,**kwargs):
  self.calls+=1;self.dest.mkdir();(self.dest/'binary').write_bytes(b'checked bytes')
  kwargs['stdout'].write('execution completed\n')
  self.assertEqual(json.loads((self.out/'summary.json').read_text())['status'],'RUNNING')
  return SimpleNamespace(returncode=0)
 def complete(self):
  journal=Journal(self.out)
  with patch('campaign.subprocess.run',side_effect=self.run_command):self.assertTrue(journal.stage('product',self.command))
  self.assertTrue(journal.finish());journal.lock.close()
 def test_verified_checkpoint_is_reused(self):
  self.complete();journal=Journal(self.out,True)
  with patch('campaign.subprocess.run')as run:self.assertTrue(journal.stage('product',self.command));run.assert_not_called()
  self.assertTrue(journal.report['stages'][0]['reused']);journal.lock.close()
 def check_corruption(self,path):
  self.complete();path.write_bytes(b'corrupted')
  journal=Journal(self.out,True)
  with patch('campaign.subprocess.run',side_effect=self.run_command):self.assertTrue(journal.stage('product',self.command))
  self.assertEqual(self.calls,2);self.assertTrue((self.out/'product.interrupted-1').exists());journal.lock.close()
 def test_output_corruption_requires_execution(self):self.check_corruption(self.dest/'binary')
 def test_log_corruption_requires_execution(self):self.check_corruption(self.out/'product.log')
 def test_changed_inputs_preserve_previous_report(self):
  self.complete();previous=(self.out/'summary.json').read_bytes()
  with patch('campaign.inputs',return_value={'source':'changed'}):
   with self.assertRaisesRegex(ValueError,'inputs changed'):Journal(self.out,True)
  self.assertEqual((self.out/'summary.json').read_bytes(),previous)
 def test_running_campaign_cannot_be_resumed_concurrently(self):
  journal=Journal(self.out)
  with self.assertRaisesRegex(RuntimeError,'already running'):Journal(self.out,True)
  journal.lock.close()
 def test_interruption_never_becomes_pass(self):
  journal=Journal(self.out)
  with patch('campaign.subprocess.run',side_effect=KeyboardInterrupt):
   with self.assertRaises(KeyboardInterrupt):journal.stage('product',self.command)
  self.assertEqual(json.loads((self.out/'summary.json').read_text())['status'],'INTERRUPTED');journal.lock.close()
  journal=Journal(self.out,True)
  with patch('campaign.subprocess.run',side_effect=self.run_command):self.assertTrue(journal.stage('product',self.command))
  self.assertFalse(journal.report['stages'][0].get('reused',False));journal.lock.close()
 def test_failed_dependency_blocks_execution(self):
  journal=Journal(self.out)
  with patch('campaign.subprocess.run')as run:self.assertFalse(journal.stage('product',self.command,dependencies=['missing']));run.assert_not_called()
  self.assertFalse(journal.finish());journal.lock.close()
