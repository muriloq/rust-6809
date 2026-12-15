import hashlib,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
import core_sysroot
ROOT=Path(__file__).resolve().parents[2]
class CoreArtifactCache(unittest.TestCase):
 def fixture(self,root):
  for file,data in {'tools/core_sysroot.py':'builder','tools/compact_float_parse.py':'parser','tools/std_paths.py':'paths','runtime/std_core_os_functions.rs':'hooks','toolchain.lock.json':'{}','targets/mc6809-unknown-none.json':'{}','build/rust/host/stage1/bin/rustc':'compiler','build/llvm/lib/libLLVM.so.24.0git':'LLVM','.sources/rust/library/core/src/lib.rs':'core'}.items():
   p=root/file;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(data)
  p=root/'.sources/rust/library/core/src/num/imp/dec2flt/mod.rs';p.parent.mkdir(parents=True);p.write_text((ROOT/'.sources/rust/library/core/src/num/imp/dec2flt/mod.rs').read_text())
  (root/'.sources/rust/library/core/src/io/error').mkdir(parents=True)
  for name in ['stdarch','portable-simd']:(root/'.sources/rust/library'/name).mkdir()
 def test_same_artifact_is_copied_and_corruption_rebuilds(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);self.fixture(root)
   def compile(cmd,**kwargs):
    cache=Path(cmd[cmd.index('--out-dir')+1]);(cache/'libcore.rlib').write_bytes(b'compiled-core')
   with patch.object(core_sysroot,'ROOT',root),patch.object(core_sysroot,'__file__',str(root/'tools/core_sysroot.py')),patch.object(core_sysroot.subprocess,'run',side_effect=compile) as run:
    _,one=core_sysroot.install('mc6809-unknown-none',root/'a')
    _,two=core_sysroot.install('mc6809-unknown-none',root/'b')
    self.assertEqual(run.call_count,1);self.assertEqual(one,two);self.assertEqual((root/'a/libcore.rlib').read_bytes(),(root/'b/libcore.rlib').read_bytes())
    (root/'build/core/mc6809-unknown-none/libcore.rlib').write_bytes(b'corrupt')
    core_sysroot.install('mc6809-unknown-none',root/'a');self.assertEqual(run.call_count,2)
    (root/'build/core/mc6809-unknown-none/core-src/src/lib.rs').write_text('corrupt source')
    core_sysroot.install('mc6809-unknown-none',root/'a');self.assertEqual(run.call_count,3)
 def test_preparation_does_not_patch_upstream_and_keeps_relative_includes(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);self.fixture(root);up=root/'.sources/rust/library/core/src/num/imp/dec2flt/mod.rs';before=up.read_bytes()
   out=root/'prepared';out.mkdir()
   with patch.object(core_sysroot,'ROOT',root):source=core_sysroot.prepare(out)
   self.assertEqual(up.read_bytes(),before);self.assertIn('coco_compact_float_parse',(source/'src/num/imp/dec2flt/mod.rs').read_text())
   self.assertEqual((out/'core').resolve(),source);self.assertEqual((source/'src/io/error/os_functions.rs').read_text(),'hooks')
 def test_float_configuration_is_explicit(self):
  self.assertNotIn('no_fp_fmt_parse',core_sysroot.FLAGS)
  self.assertIn('feature="optimize_for_size"',core_sysroot.FLAGS);self.assertIn('coco_compact_float_parse',core_sysroot.FLAGS)
class CoreFloatVectors(unittest.TestCase):
 def test_parser_corpora_and_all_result_words(self):
  import re
  cases={c['id']:c for c in json.loads((ROOT/'tests/core_float.json').read_text())}
  for width in [32,64]:
   source=(ROOT/f'tests/std/float_parse_boundaries{width}.rs').read_text();pairs=re.findall(r'\("([^"\n]*)",0x([0-9a-f]+)u'+str(width)+r'\)',source)
   generated=(ROOT/f'tests/core_float/core_parse{width}.rs').read_text();texts=json.loads(generated.split('=&',1)[1].split(';',1)[0]);self.assertEqual(texts,[s for s,b in pairs]+['NaN','-NaN','nan','NAN','inf','+inf','Infinity','','.','1e',' 1','1 ','1_0','+-1','NaNn'])
   vectors=cases[f'core_parse{width}']['vectors']
   for index,(_,bits) in enumerate(pairs):
    for half in range(2 if width==64 else 1):self.assertEqual(next(v['expected'] for v in vectors if v['input']==[index,0,half]),(int(bits,16)>>(half*32))&0xffffffff)

class CoreIdentityAudit(unittest.TestCase):
 def test_different_std_core_is_rejected(self):
  import test_unified_core
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp)
   for suffix in ['none','decb','os9']:
    triple='mc6809-unknown-'+suffix
    native=root/'build/sysroot/lib/rustlib'/triple/'lib/libcore.rlib';native.parent.mkdir(parents=True);native.write_bytes(b'core')
    cache=root/'build/core'/triple/'libcore.rlib';cache.parent.mkdir(parents=True);cache.write_bytes(b'core')
    native.with_name('core-build.json').write_text(json.dumps(dict(artifact_sha256=hashlib.sha256(b'core').hexdigest(),features=['float-parse','float-format'],command=[],source_sha256={},fingerprint='example')))
    if suffix!='none':
     std=root/('build/std-os9' if suffix=='os9' else 'build/std')/'sysroot/lib/rustlib'/triple/'lib/libcore.rlib';std.parent.mkdir(parents=True);std.write_bytes(b'core')
   with patch.object(test_unified_core,'ROOT',root):
    self.assertEqual(len(test_unified_core.core_identity()),3)
    std.write_bytes(b'old core without floats')
    with self.assertRaisesRegex(ValueError,'artifacts differ'):test_unified_core.core_identity()
