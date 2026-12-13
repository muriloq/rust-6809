import json
from pathlib import Path
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from qualify_coco_hardware import expectations,verify
from ebdt_disk import disk_image


class HardwareResultProtocol(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  self.token=bytes.fromhex('1234567890abcdef');(self.root/'hardware.json').write_text(json.dumps({'nonce':self.token.hex()}))
  self.files=expectations(self.token);self.files['HWRET.BIN']=self.token.hex().upper().encode()+b'\r'
 def image(self):
  p=self.root/'returned.dsk';p.write_bytes(disk_image([(n,1,0,b) for n,b in self.files.items()]));return p
 def test_complete_files_and_basic_return_are_required(self):
  r=verify(self.image(),self.root,'test-fixture');self.assertEqual(r['status'],'PASS');self.assertEqual(r['execution_origin'],'test-fixture');self.assertTrue(r['basic_return_verified'])
 def test_missing_basic_marker_is_not_completion(self):
  del self.files['HWRET.BIN']
  with self.assertRaisesRegex(ValueError,'post-EXEC'):verify(self.image(),self.root,'test-fixture')
 def test_stale_run_nonce_is_rejected(self):
  self.files['HWRESULT.BIN']=b'oldnonce'+self.files['HWRESULT.BIN'][8:]
  with self.assertRaisesRegex(ValueError,'HWRESULT'):verify(self.image(),self.root,'test-fixture')
 def test_page_boundary_corruption_is_rejected(self):
  data=bytearray(self.files['HWTEST.BIN']);data[256]^=1;self.files['HWTEST.BIN']=bytes(data)
  with self.assertRaisesRegex(ValueError,'HWTEST'):verify(self.image(),self.root,'test-fixture')
