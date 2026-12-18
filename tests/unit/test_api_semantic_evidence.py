"""Reject stale reviewed API annotations before expensive emulator campaigns."""
import hashlib,json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
class SemanticEvidence(unittest.TestCase):
 def test_annotations_match_reviewed_sources(self):
  for rule in json.loads((ROOT/'tools/api/semantics.json').read_text())['rules']:
   with self.subTest(api=rule['prefix']):
    source=ROOT/rule['evidence']
    self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(),rule['evidence_sha256'],
                     'Review the semantic annotation after changing its evidence source')
