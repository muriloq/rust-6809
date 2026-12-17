"""One pinned, float-enabled core artifact per MC6809 target, shared by all sysroots."""
import fcntl,hashlib,json,os,shutil,subprocess
from pathlib import Path
from compact_float_parse import apply
from std_paths import remap_paths
ROOT=Path(__file__).resolve().parents[1]
def llvm_library():
 candidate=Path(os.environ.get('COCO_LLVM_LIBRARY',ROOT/'build/llvm/lib/libLLVM.so.24.0git')).resolve()
 try:candidate.relative_to(ROOT)
 except ValueError:candidate=ROOT/'build/llvm/lib/libLLVM.so.24.0git'
 return candidate
FLAGS=['-Cpanic=abort','-Copt-level=z','-Ccodegen-units=1','-Zforce-unstable-if-unmarked','--cfg','feature="optimize_for_size"','--cfg','coco_compact_float_parse']
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def prepare(parent):
 parent=Path(parent);source=parent/'core-src'
 if source.exists():shutil.rmtree(source)
 shutil.copytree(ROOT/'.sources/rust/library/core',source)
 shutil.copyfile(ROOT/'runtime/std_core_os_functions.rs',source/'src/io/error/os_functions.rs')
 core_link=parent/'core'
 if not core_link.exists():core_link.symlink_to(source,target_is_directory=True)
 parser=source/'src/num/imp/dec2flt/mod.rs';parser.write_text(apply(parser.read_text()))
 for name in ('stdarch','portable-simd'):
  link=parent/name
  if not link.exists():link.symlink_to(ROOT/'.sources/rust/library'/name,target_is_directory=True)
 return source

def install(triple,destination):
 target=ROOT/'targets'/(triple+'.json')
 if triple not in ('mc6809-unknown-none','mc6809-unknown-decb','mc6809-unknown-os9'):raise ValueError('unsupported core target')
 cache=ROOT/'build/core'/triple;cache.mkdir(parents=True,exist_ok=True)
 with (cache/'build.lock').open('w') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  compiler=ROOT/'build/rust/host/stage1/bin/rustc'
  inputs=[Path(__file__),ROOT/'tools/compact_float_parse.py',ROOT/'tools/std_paths.py',ROOT/'runtime/std_core_os_functions.rs',ROOT/'toolchain.lock.json',target,compiler,llvm_library(),*sorted((compiler.parent.parent/'lib').glob('librustc_driver*.so'))]
  for name in ('core','stdarch','portable-simd'):inputs+=sorted((ROOT/'.sources/rust/library'/name).rglob('*.rs'))
  hashes={str(p.relative_to(ROOT)):sha(p) for p in inputs if p.is_file()}
  fingerprint=hashlib.sha256(json.dumps(dict(sources=hashes,flags=FLAGS),sort_keys=True).encode()).hexdigest()
  record=cache/'build.json';artifact=cache/'libcore.rlib'
  previous=json.loads(record.read_text()) if record.exists() else {}
  prepared={str(p.relative_to(cache)):sha(p) for p in sorted((cache/'core-src').rglob('*.rs'))} if (cache/'core-src').exists() else {}
  if previous.get('fingerprint')!=fingerprint or not artifact.exists() or previous.get('artifact_sha256')!=sha(artifact) or previous.get('prepared_source_sha256')!=prepared:
   source=prepare(cache);sysroot=cache/'sysroot';sysroot.mkdir(exist_ok=True)
   cmd=[str(compiler),'-Zunstable-options','--edition=2024','--crate-name=core','--crate-type=rlib','--target',str(target),'--sysroot',str(sysroot),*FLAGS,*remap_paths(ROOT,library_sources=cache),'--out-dir',str(cache),str(source/'src/lib.rs')]
   env=dict(os.environ,RUSTC_BOOTSTRAP='1')
   with (cache/'compile.log').open('w') as log:
    log.write(repr(cmd)+'\n');log.flush();subprocess.run(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
   prepared={str(p.relative_to(cache)):sha(p) for p in sorted(source.rglob('*.rs'))}
   previous=dict(prepared_source_sha256=prepared,target=triple,features=['integer-format','float-format','float-parse','compact-exact-decimal-fallback','serialized-os-error-hooks'],fingerprint=fingerprint,source_sha256=hashes,artifact_sha256=sha(artifact),command=cmd)
   record.write_text(json.dumps(previous,indent=2)+'\n')
  destination=Path(destination);destination.mkdir(parents=True,exist_ok=True)
  shutil.copyfile(artifact,destination/'libcore.rlib')
  (destination/'core-build.json').write_text(json.dumps(previous,indent=2)+'\n')
  return cache/'core-src',previous
