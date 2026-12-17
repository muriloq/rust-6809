#!/usr/bin/env python3
"""Reconstruct the LLVM patch in a temporary tree and compare local sources."""
import argparse,hashlib,json,re,runpy,shutil,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'tools'))
p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,default=root/'build/patch-verification.json');args=p.parse_args()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
patch=root/'patches/llvm-mc6809-rust.patch'
files=re.findall(r'^\+\+\+ b/(.+)$',patch.read_text(),re.M)
with tempfile.TemporaryDirectory(prefix='coco-patch-') as folder:
 temp=Path(folder);(temp/'.tools').mkdir();(temp/'patches').mkdir()
 for f in (root/'.tools').glob('*original*'):
  if f.is_file():shutil.copyfile(f,temp/'.tools'/f.name)
 for name in files:
  dest=temp/'.sources/llvm'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(root/'.sources/llvm'/name,dest)
 superopt=Path('patches/llvm-mc6809-superopt.patch')
 shutil.copyfile(root/superopt,temp/superopt)
 # Reconstruct pristine inputs for the static patch, including added tests.
 # Several fragments touch the same LLVM source file; reverse them in the
 # opposite order in which the generator appends them.
 fragments=[f for f in re.split(r'(?m)(?=^--- )',superopt.read_text()) if f.strip()]
 for fragment in reversed(fragments):
  subprocess.run(['git','apply','--reverse','--directory=.sources/llvm','-'],cwd=temp,input=fragment.encode(),check=True)
 ns=runpy.run_path(str(root/'tools/patch_llvm.py'));fn=ns['main'];fn.__globals__['ROOT']=temp
 fn();assert (temp/'patches/llvm-mc6809-rust.patch').read_bytes()==patch.read_bytes(),'patch reproduction differs'
 for name in files:assert sha(temp/'.sources/llvm'/name)==sha(root/'.sources/llvm'/name),'built source differs: '+name
 before={name:sha(temp/'.sources/llvm'/name) for name in files};fn()
 assert before=={name:sha(temp/'.sources/llvm'/name) for name in files},'not idempotent'
 report=dict(status='PASS',files=len(files),patch_sha256=sha(patch),reproduces_local_llvm_sources=True,idempotent=True)
args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(report,indent=2)+'\n');print(report)
