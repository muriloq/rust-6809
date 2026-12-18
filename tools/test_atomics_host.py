#!/usr/bin/env python3
"""Force the critical-section fallback on the host and run threaded unit tests."""
import argparse,json,os,subprocess
from pathlib import Path
from atomic_dependencies import build
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);rustc=ROOT/'.tools/bootstrap/bin/rustc'
 links=build(rustc,out,'2',out/'compile.log',arc=True,force_fallback=True)
 from smoke import command,runtime_flags
 runtime_links=runtime_flags({},rustc,out,'2',out/'compile.log')
 command([rustc,'--edition=2024','--test','--crate-name=coco_runtime','--cfg','feature="alloc"','--cfg','feature="atomics"','--cfg','feature="arc"',*links,*runtime_links,ROOT/'crates/coco-runtime/src/lib.rs','-o',out/'tests'],out/'compile.log','COMPILE_FAIL')
 with(out/'tests.log').open('w')as log:r=subprocess.run([str(out/'tests')],stdout=log,stderr=log,timeout=120)
 # Independent fixture insists on the fallback and tests contended RMW.
 source=out/'contention.rs';source.write_text('''extern crate portable_atomic;
use portable_atomic::{AtomicU32,Ordering};static COUNT:AtomicU32=AtomicU32::new(0);
fn main(){assert!(!AtomicU32::is_lock_free());let mut threads=Vec::new();for _ in 0..8{threads.push(std::thread::spawn(||{for _ in 0..10000{COUNT.fetch_add(1,Ordering::SeqCst);}}));}for t in threads{t.join().unwrap();}assert_eq!(COUNT.load(Ordering::Acquire),80000);}
''')
 command([rustc,'--edition=2024',*links,source,'-o',out/'contention'],out/'compile.log','COMPILE_FAIL')
 with(out/'contention.log').open('w')as log:s=subprocess.run([str(out/'contention')],stdout=log,stderr=log,timeout=120)
 status='PASS'if r.returncode==0 and s.returncode==0 else'FAIL';(out/'summary.json').write_text(json.dumps(dict(status=status,forced_critical_section=True,contended_increments=80000),indent=2)+'\n');return 0 if status=='PASS'else 1
if __name__=='__main__':raise SystemExit(main())
