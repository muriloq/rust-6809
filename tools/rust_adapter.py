"""Compile a shared Rust test adapter separately; application O0 stays optnone."""
import hashlib,json,os,subprocess
from pathlib import Path
from std_paths import remap_paths
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def build(name,source,out,sysroot=None):
 if not name.isidentifier() or not name.isascii():raise ValueError('invalid Rust adapter crate name')
 source=Path(source).resolve();out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
 compiler=ROOT/('build/rust/host/stage1/bin/rustc' if sysroot else '.tools/bootstrap/bin/rustc')
 artifact=out/('lib'+name+'.rlib')
 cmd=[str(compiler),'--edition=2024','--crate-type=rlib','--crate-name='+name,'-Cpanic=abort','-Copt-level=z','-Cembed-bitcode=yes','--emit=link,asm,llvm-ir',str(source),'-o',str(artifact)]
 if sysroot:cmd+=['-Zunstable-options','-Zcrate-attr=feature(std_decb)','--target',str(ROOT/'targets/mc6809-unknown-os9.json'),'--sysroot',str(Path(sysroot).resolve())]
 cmd+=remap_paths(ROOT,application_sources=source.parent)
 env=dict(os.environ,RUSTC_BOOTSTRAP='1',PATH=str(ROOT/'tools')+os.pathsep+os.environ['PATH'])
 with (out/'compile.log').open('w') as log:
  log.write(repr(cmd)+'\n');log.flush();subprocess.run(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
 record=dict(name=name,source=str(source),source_sha256=sha(source),artifact_sha256=sha(artifact),compiler_sha256=sha(compiler),opt='z',platform='os9' if sysroot else 'host',command=cmd)
 (out/'build.json').write_text(json.dumps(record,indent=2)+'\n')
 return artifact,record

def audit(record,out,source,platform):
 out=Path(out);source=Path(source);name=record['name'];artifact=out/('lib'+name+'.rlib')
 compiler=ROOT/('build/rust/host/stage1/bin/rustc' if platform=='os9' else '.tools/bootstrap/bin/rustc')
 if record['platform']!=platform or record['opt']!='z' or record['source_sha256']!=sha(source):raise ValueError('Rust adapter source or optimization changed')
 if record['artifact_sha256']!=sha(artifact) or record['compiler_sha256']!=sha(compiler):raise ValueError('Rust adapter artifact or compiler changed')
 for flag in ['--crate-type=rlib','--crate-name='+name,'-Copt-level=z','-Cpanic=abort','-Cembed-bitcode=yes']:
  if flag not in record['command']:raise ValueError('Rust adapter command changed: '+flag)
 frozen=json.loads((out/'build.json').read_text())
 if frozen!=record:raise ValueError('Rust adapter build record changed')
