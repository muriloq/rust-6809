#!/usr/bin/env python3
"""Inspect a relocatable SDK or install its checksum-pinned external runtime."""
import argparse,hashlib,json,os,platform,subprocess,tarfile
from pathlib import Path
from setup import fetch
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('action',choices=['doctor','install-runtime']);p.add_argument('--archive',type=Path);p.add_argument('--jobs',type=int,default=4);a=p.parse_args()
 if a.action=='doctor':
  required=['.tools/bootstrap/bin/cargo','.tools/bootstrap/bin/rustc','build/rust/host/stage1/bin/rustc','build/llvm/bin/clang','build/llvm/lib/libLLVM.so.24.0git','.sources/mc6809/bin/llvm-ar','build/sysroot/lib/rustlib/mc6809-unknown-decb/lib/libcompiler_builtins.rlib']
  missing=[name for name in required if not (ROOT/name).exists()]
  host_ok=platform.system()=='Linux'and platform.machine()=='x86_64'
  print(json.dumps(dict(version=(ROOT/'VERSION').read_text().strip(),host_supported=host_ok,missing=missing,next_step='./rust-coco install-runtime'if missing else'ready'),indent=2));return int(not host_ok or bool(missing))
 lock=json.loads((ROOT/'toolchain.lock.json').read_text());expected=lock['linux_x86_64_toolchain_sha256']
 archive=a.archive.resolve()if a.archive else fetch('https://github.com/markrvmurray/llvm-mc6809/releases/download/'+lock['llvm_mc6809_release']+'/mc6809-toolchain-'+lock['llvm_mc6809_release']+'-linux-x86_64.tar.xz',ROOT/'.tools/mc6809.tar.xz',expected)
 if sha(archive)!=expected:raise SystemExit('external runtime archive checksum mismatch')
 dest=ROOT/'.sources/mc6809';dest.mkdir(parents=True,exist_ok=True)
 # The exact locked archive is trusted; reject unexpected absolute/parent paths
 # before GNU tar strips its single upstream top-level directory.
 with tarfile.open(archive)as tar:
  for member in tar.getmembers():
   if member.name.startswith('/')or'..'in Path(member.name).parts:raise SystemExit('unsafe archive path')
 subprocess.run(['tar','xf',str(archive),'--strip-components=1','-C',str(dest)],check=True)
 subprocess.run([os.sys.executable,str(ROOT/'tools/build.py'),'--core-only','--jobs',str(a.jobs)],check=True)
 return 0
if __name__=='__main__':raise SystemExit(main())
