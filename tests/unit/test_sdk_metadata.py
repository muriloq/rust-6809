import hashlib,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools'))
import sdk
class SDKMetadata(unittest.TestCase):
 def test_wrong_runtime_checksum_is_rejected_before_extraction(self):
  with tempfile.TemporaryDirectory()as directory:
   root=Path(directory);(root/'toolchain.lock.json').write_text(json.dumps({'linux_x86_64_toolchain_sha256':'0'*64}));archive=root/'bad.tar.xz';archive.write_bytes(b'wrong archive')
   with patch.object(sdk,'ROOT',root),patch.object(sys,'argv',['sdk.py','install-runtime','--archive',str(archive)]),self.assertRaisesRegex(SystemExit,'checksum mismatch'):sdk.main()
   self.assertFalse((root/'.sources/mc6809').exists())
 def test_libm_matches_vendored_pin(self):
  parent=ROOT/'crates/coco-runtime/vendor/libm';manifest=json.loads((parent/'VENDORED.json').read_text())
  for name,digest in manifest['sha256'].items():self.assertEqual(hashlib.sha256((parent/name).read_bytes()).hexdigest(),digest,name)
 def test_crate_versions_and_licenses_match_release(self):
  version=(ROOT/'VERSION').read_text().strip()
  for manifest in (ROOT/'crates').glob('*/Cargo.toml'):
   text=manifest.read_text();self.assertIn('version = "'+version+'"',text);self.assertIn('license = "MIT OR Apache-2.0"',text)
