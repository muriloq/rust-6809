#!/usr/bin/env python3
"""Compile-fail contracts: tokens and borrows cannot escape; guards are local."""
import argparse,json,os,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def check(folder):
 folder.mkdir(parents=True,exist_ok=True)
 rustc=ROOT/'build/rust/host/stage1/bin/rustc'
 flags=[str(rustc),'-Zunstable-options','--edition=2024','--crate-type=rlib','--target',str(ROOT/'targets/mc6809-unknown-none.json'),'--sysroot',str(ROOT/'build/sysroot'),'-Cpanic=abort','-Copt-level=2','--out-dir',str(folder)]
 env=dict(os.environ,RUSTC_BOOTSTRAP='1')
 from smoke import runtime_flags
 target_flags=['-Zunstable-options','--target',str(ROOT/'targets/mc6809-unknown-none.json'),'--sysroot',str(ROOT/'build/sysroot'),'-Cpanic=abort']
 flags+=runtime_flags({},rustc,folder,'2',folder/'runtime-compile.log',target_flags,env)+['-Ldependency='+str(folder)]
 with (folder/'runtime-compile.log').open('a')as log:subprocess.run([*flags,'--crate-name=coco_runtime',str(ROOT/'crates/coco-runtime/src/lib.rs')],check=True,stdout=log,stderr=log,env=env)
 cases={
  'token_escape':("use coco_runtime::critical::*;pub fn bad()->CriticalSection<'static>{with(|cs|cs)}",'lifetime may not live long enough'),
  'borrow_escape':("use coco_runtime::critical::*;use core::cell::Cell;static M:Mutex<Cell<u16>>=Mutex::new(Cell::new(0));pub fn bad()->&'static Cell<u16>{with(|cs|M.borrow(cs))}",'lifetime may not live long enough'),
  'token_send':("use coco_runtime::critical::*;fn send<T:Send>(){}pub fn bad(){send::<CriticalSection<'static>>();}",'cannot be sent between threads safely'),
  'guard_send':("fn send<T:Send>(){}pub fn bad(){send::<coco_runtime::interrupts::Guard>();}",'cannot be sent between threads safely'),
  'audio_alias':('use coco_runtime::basic::Firmware;pub fn bad(f:&mut Firmware){let mut a=f.audio();let _=f.joysticks();let _=a.sample(0);}','cannot borrow `*f` as mutable more than once'),
  'nested_valid':('use coco_runtime::critical::*;use core::cell::Cell;pub fn good(){let m=Mutex::new(Cell::new(1));with(|cs|{m.borrow(cs).set(2);with(|inner|m.borrow(inner).set(3));});}',None)
 }
 rows=[]
 for name,(body,error) in cases.items():
  src=folder/(name+'.rs');src.write_text('#![no_std]\nextern crate coco_runtime;\n'+body+'\n')
  result=subprocess.run([*flags,'--emit=metadata','--extern=coco_runtime='+str(folder/'libcoco_runtime.rlib'),str(src)],capture_output=True,text=True,env=env)
  (folder/(name+'.log')).write_text(result.stderr)
  assert (result.returncode==0 if error is None else result.returncode!=0 and error in result.stderr),(name,result.stderr)
  rows.append(dict(id=name,expected='compiled' if error is None else 'rejected',status='PASS'))
 (folder/'summary.json').write_text(json.dumps(dict(status='PASS',checks=rows),indent=2)+'\n')
if __name__=='__main__':
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();check(a.output);print('critical type contracts PASS')
