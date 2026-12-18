#!/usr/bin/env python3
"""Export clean, commit-bound source and relocatable compiler SDK archives."""
import argparse,gzip,hashlib,json,os,shutil,subprocess,tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb')as f:
  for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
 return h.hexdigest()
def identity():
 if subprocess.check_output(['git','status','--porcelain'],cwd=ROOT):raise RuntimeError('release requires a clean Git tree')
 return subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
def hardcopy(src,dst):
 src=Path(src).resolve()
 try:os.link(src,dst)
 except OSError:shutil.copy2(src,dst)
 return dst
def build(output,qualification=None):
 commit=identity();output=Path(output).resolve()
 if output.exists():raise ValueError('fresh output directory required')
 output.mkdir(parents=True);version=(ROOT/'VERSION').read_text().strip();name='rust-coco-'+version
 qualified=False
 if qualification:
  q=json.loads(Path(qualification).read_text())
  if q.get('status')!='PASS'or q.get('commit')!=commit:raise ValueError('qualification does not match current commit')
  qualified=True
 files=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).split(b'\0')
 stage=output/'stage'/name;stage.mkdir(parents=True)
 for raw in files:
  if not raw:continue
  file=Path(raw.decode());dest=stage/file;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/file,dest)
 # Prebuilt compiler/host tools only. Never copy MC6809 runtimes, native target
 # archives, firmware, disks, emulator binaries or the private test-media tree.
 for name_ in ['.tools/bootstrap','build/rust/host/stage1','.sources/rust/library']:
  shutil.copytree(ROOT/name_,stage/name_,copy_function=hardcopy,ignore=shutil.ignore_patterns('__pycache__','.git','target',*(['rustc-src','src']if name_=='build/rust/host/stage1'else[])))
 for name_ in ['build/llvm/bin/clang','build/llvm/bin/clang-24','build/llvm/bin/llc','build/llvm/bin/llvm-config','build/llvm/lib/libLLVM.so.24.0git','build/llvm/lib/libclang-cpp.so.24.0git']:
  dest=stage/name_;dest.parent.mkdir(parents=True,exist_ok=True);hardcopy(ROOT/name_,dest)
 for name_ in ['LICENSE-MIT','LICENSE-APACHE','COPYRIGHT']:
  if (ROOT/'.sources/rust'/name_).exists():shutil.copy2(ROOT/'.sources/rust'/name_,stage/'.sources/rust'/name_)
 shutil.copytree(ROOT/'.sources/rust/LICENSES',stage/'.sources/rust/LICENSES')
 notice=stage/'third-party';notice.mkdir();shutil.copy2(ROOT/'.sources/llvm/llvm/LICENSE.TXT',notice/'LLVM-LICENSE.TXT')
 checker=stage/'.sources/llvm/tools/os9-module-check';checker.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/'.sources/llvm/tools/os9-module-check',checker)
 for triple in ['mc6809-unknown-none','mc6809-unknown-decb','mc6809-unknown-os9']:
  for lib in ['libcore.rlib','liballoc.rlib']:
   rel=Path('build/sysroot/lib/rustlib')/triple/'lib'/lib;dest=stage/rel;dest.parent.mkdir(parents=True,exist_ok=True);hardcopy(ROOT/rel,dest)
 forbidden={'.rom','.dsk','.dmk','.vhd','.os9','.bin'}
 hashes={}
 for path in sorted(stage.rglob('*')):
  if not path.is_file():continue
  rel=path.relative_to(stage)
  if path.suffix.lower()in forbidden or path.name in ['FPO9','Float09.bin']or str(rel).startswith('.sources/mc6809/'):
   raise RuntimeError('excluded media/runtime in SDK: '+str(rel))
  hashes[str(rel)]=sha(path)
 manifest=dict(version=version,commit=commit,qualified=qualified,requires_release_ready_sidecar=True,host='x86_64-unknown-linux-gnu',
  external_runtime='install separately with ./rust-coco install-runtime',files_sha256=hashes)
 if qualification:manifest['qualification']=json.loads(Path(qualification).read_text())
 (stage/'SDK-MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
 sdk=output/(name+'-linux-x86_64.tar.gz')
 epoch=int(subprocess.check_output(['git','show','-s','--format=%ct',commit],cwd=ROOT,text=True))
 def normalized(info):
  info.uid=info.gid=0;info.uname=info.gname='';info.mtime=epoch;return info
 with sdk.open('wb')as raw:
  with gzip.GzipFile(filename='',mode='wb',fileobj=raw,compresslevel=3,mtime=epoch)as zipped:
   with tarfile.open(fileobj=zipped,mode='w',dereference=True)as tar:tar.add(stage,arcname=name,filter=normalized)
 source=output/(name+'-source.tar.gz')
 subprocess.run(['git','archive','--format=tar.gz','--prefix='+name+'/', '-o',str(source),commit],cwd=ROOT,check=True)
 result=dict(status='PASS',version=version,commit=commit,qualified=qualified,
  artifacts={p.name:dict(bytes=p.stat().st_size,sha256=sha(p))for p in [sdk,source]})
 (output/'manifest.json').write_text(json.dumps(result,indent=2)+'\n')
 (output/'SHA256SUMS').write_text(''.join(v['sha256']+'  '+name_+'\n'for name_,v in result['artifacts'].items()))
 return result
if __name__=='__main__':
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--qualification',type=Path);a=p.parse_args();print(json.dumps(build(a.output,a.qualification),indent=2))
