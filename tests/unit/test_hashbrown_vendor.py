import hashlib
import json
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[2]
class VendorIntegrity(unittest.TestCase):
 def test_pinned_hashbrown_files(self):
  root=ROOT/'crates/coco-runtime/vendor/hashbrown';record=json.loads((root/'ORIGIN.json').read_text())
  self.assertEqual(record['version'],'0.17.1')
  for name,digest in record['sha256'].items():self.assertEqual(hashlib.sha256((root/name).read_bytes()).hexdigest(),digest,name)
