import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
import rust_adapter
from l1_std_cases import ROOT,render_std_float,float_vectors,specs,panic_specs
class SharedFloatCorpus(unittest.TestCase):
 def test_all_literals_and_special_strings_are_preserved(self):
  import re,ast
  original=(ROOT/'tests/std/float_parse64_l1.rs').read_text();std=render_std_float()
  self.assertEqual(float_vectors(std),float_vectors(original));self.assertEqual(len(float_vectors(std)),21)
  strings=lambda text:[ast.literal_eval(v) for v in re.findall(r'for s in &?(\[[^\]]*\])',text)]
  self.assertEqual(strings(std),strings(original));self.assertEqual(sum(map(len,strings(std))),15)
  self.assertEqual((ROOT/'tests/std/float_parse64_std_l1.rs').read_text(),std)
 def test_std_entry_and_separate_transport(self):
  std=render_std_float();self.assertNotIn('no_std',std);self.assertNotIn('no_main',std)
  s=next(s for s in specs() if s['id']=='float_parse64_std_l1')
  self.assertFalse(s.get('freestanding',False));self.assertEqual(s['optimization_witness'],'run')
  self.assertIn('l1_float_std_transport',s['rust_libraries'])
 def test_panic_oracle_contains_newline_byte_and_index(self):
  v=panic_specs()[0]['vectors'][0];self.assertEqual(v['expected_exit'],101)
  packet=v['target_output_contains'][0];self.assertEqual(bytes.fromhex(packet[4:]),bytes.fromhex('000a0a000000000000008000000000000000'))
class RustAdapterEvidence(unittest.TestCase):
 def fixture(self,root):
  compiler=root/'.tools/bootstrap/bin/rustc';compiler.parent.mkdir(parents=True);compiler.write_bytes(b'compiler')
  source=root/'adapter.rs';source.write_text('pub fn test(){}')
  out=root/'build';out.mkdir();(out/'libtransport.rlib').write_bytes(b'rlib')
  r=dict(name='transport',source_sha256=rust_adapter.sha(source),artifact_sha256=rust_adapter.sha(out/'libtransport.rlib'),compiler_sha256=rust_adapter.sha(compiler),platform='host',opt='z',command=['--crate-type=rlib','--crate-name=transport','-Copt-level=z','-Cpanic=abort','-Cembed-bitcode=yes'])
  (out/'build.json').write_text(json.dumps(r));return out,source,r
 def test_frozen_library_and_compiler_are_checked(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);out,source,r=self.fixture(root)
   with patch.object(rust_adapter,'ROOT',root):
    rust_adapter.audit(r,out,source,'host');(out/'libtransport.rlib').write_bytes(b'mutated')
    with self.assertRaisesRegex(ValueError,'artifact'):rust_adapter.audit(r,out,source,'host')
 def test_optimization_and_source_are_checked(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);out,source,r=self.fixture(root)
   with patch.object(rust_adapter,'ROOT',root):
    bad=dict(r,opt='0')
    with self.assertRaises(ValueError):rust_adapter.audit(bad,out,source,'host')
    source.write_text('changed')
    with self.assertRaises(ValueError):rust_adapter.audit(r,out,source,'host')
 def test_invalid_crate_name_rejected_before_compilation(self):
  for name in ['../escape','a/b','a-b','á']:
   with self.assertRaises(ValueError):rust_adapter.build(name,'missing.rs','unused')
