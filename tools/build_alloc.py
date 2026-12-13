#!/usr/bin/env python3
"""Build full upstream alloc against the existing pinned core, preserving old rlibs."""
import argparse,hashlib,json,os,shutil,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--target',choices=['decb','rom','os9','all'],default='all');args=p.parse_args()
 targets=['decb','rom','os9'] if args.target=='all' else [args.target]
 out=ROOT/'build/alloc-expanded';out.mkdir(exist_ok=True)
 for target in targets:
  triple='mc6809-unknown-'+('none' if target=='rom' else target)
  folder=out/triple;folder.mkdir(exist_ok=True)
  cmd=[str(ROOT/'build/rust/host/stage1/bin/rustc'),'-Zunstable-options','--crate-name','alloc','--edition=2024','--crate-type=rlib','--target',str(ROOT/'targets'/(triple+'.json')),'--sysroot',str(ROOT/'build/sysroot'),'-Cpanic=abort','-Copt-level=2','-Zforce-unstable-if-unmarked','--out-dir',str(folder),str(ROOT/'.sources/rust/library/alloc/src/lib.rs')]
  with (folder/'build.log').open('w') as log:subprocess.run(cmd,env=dict(os.environ,RUSTC_BOOTSTRAP='1'),stdout=log,stderr=subprocess.STDOUT,check=True)
  dest=ROOT/'build/sysroot/lib/rustlib'/triple/'lib/liballoc.rlib'
  if dest.exists() and dest.read_bytes()!=(folder/'liballoc.rlib').read_bytes():
   old=out/'history'/str(time.time_ns())/triple;old.mkdir(parents=True);shutil.copyfile(dest,old/'liballoc.rlib')
  shutil.copyfile(folder/'liballoc.rlib',dest)
  info=ROOT/'build/build-info.json';hashes=json.loads(info.read_text());hashes[str(dest.relative_to(ROOT))]=hashlib.sha256(dest.read_bytes()).hexdigest();info.write_text(json.dumps(hashes,indent=2)+'\n')
  print(triple,'full alloc installed',flush=True)
if __name__=='__main__':main()
