"""Only pre-entry debugger timeouts may retry the unchanged disk image."""
import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
import execute_library_examples as examples
class StartupRetry(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.package=Path(self.temp.name)/'package';self.package.mkdir();(self.package/'test.dsk').write_bytes(b'unchanged disk')
  self.folder=Path(self.temp.name)/'execution';self.folder.mkdir()
 def test_entry_timeout_preserves_failed_attempt_and_retries(self):
  (self.folder/'stage.txt').write_text('waiting for coco_main\n');(self.folder/'xroar.log').write_text('initial evidence')
  with patch.object(examples,'_decb_product_once',side_effect=[TimeoutError(),{'result':0}])as run:
   result=examples.decb_product(self.package,self.folder,False)
  self.assertEqual(run.call_count,2);self.assertEqual(result['result'],0)
  self.assertEqual((self.folder/'xroar.log').read_text(),'initial evidence')
  self.assertEqual(run.call_args.kwargs['startup_poll'],0.001)
  self.assertEqual(result['startup_retry']['initial_attempt'],str(self.folder))
 def test_program_timeout_is_not_retried(self):
  (self.folder/'stage.txt').write_text('waiting for coco_main return\n')
  with patch.object(examples,'_decb_product_once',side_effect=TimeoutError())as run:
   with self.assertRaises(TimeoutError):examples.decb_product(self.package,self.folder,False)
   self.assertEqual(run.call_count,1)
 def test_second_startup_timeout_fails(self):
  (self.folder/'stage.txt').write_text('waiting for coco_main\n')
  with patch.object(examples,'_decb_product_once',side_effect=TimeoutError())as run:
   with self.assertRaises(TimeoutError):examples.decb_product(self.package,self.folder,False)
   self.assertEqual(run.call_count,2)
 def test_changed_artifact_is_not_retried(self):
  (self.folder/'stage.txt').write_text('waiting for coco_main\n')
  def change(*args,**kwargs):
   (self.package/'test.dsk').write_bytes(b'changed disk');raise TimeoutError()
  with patch.object(examples,'_decb_product_once',side_effect=change)as run:
   with self.assertRaisesRegex(examples.RunnerError,'artifact changed'):examples.decb_product(self.package,self.folder,False)
   self.assertEqual(run.call_count,1)
