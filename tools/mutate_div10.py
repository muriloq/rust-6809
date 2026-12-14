#!/usr/bin/env python3
"""Prove the native quotient regression detects a real arithmetic mutation.

Only a private sysroot/archive changes; the compiler and regression oracle do not.
"""
import argparse,hashlib,json,shutil,subprocess,sys
from pathlib import Path
from native_cc import driver
ROOT=Path(__file__).resolve().parents[1]

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if out.exists():p.error('fresh output required')
 out.mkdir(parents=True);original=ROOT/'build/std-os9/sysroot';sysroot=out/'sysroot';shutil.copytree(original,sysroot)
 shutil.copyfile(original.parent/'build.json',out/'build.json')
 source=(ROOT/'runtime/udivdi10.S').read_text();anchor=' stb ,x+'
 if source.count(anchor)!=1:raise RuntimeError('mutation anchor changed')
 mutated=source.replace(anchor,' eorb #1\n'+anchor)
 (out/'mutant.S').write_text(mutated);obj=out/'coco_udivdi10.o'
 subprocess.run([driver('os9'),'-mcpu=mc6809','-c',out/'mutant.S','-o',obj],check=True)
 archive=sysroot/'lib/rustlib/mc6809-unknown-os9/lib/libcoco_builtins.a'
 subprocess.run([ROOT/'.sources/mc6809/bin/llvm-ar','rcs',archive,obj],check=True)
 command=[sys.executable,'tools/test_std_os9.py','--output',str(out/'execution'),'--sysroot',str(sysroot),'--cases','arith_u64_div10','--opt','2','--jobs','1']
 with (out/'execution.log').open('w') as log:run=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=300)
 row=json.loads((out/'execution/nitros9-l2/arith_u64_div10/O2/result.json').read_text())
 caught=run.returncode!=0 and row.get('host')=='PASS' and row.get('status')=='PANIC_OR_TRAP' and row.get('child_exit')==101 and row.get('completed') and not row.get('verified')
 report=dict(status='PASS' if caught else 'FAIL',mutation='flip low bit of every computed quotient byte with EORB #1',
  mutated_source_sha256=hashlib.sha256(mutated.encode()).hexdigest(),original_source_sha256=hashlib.sha256(source.encode()).hexdigest(),
  observed=row,returncode=run.returncode,oracle='unchanged explicit Python integer expectations')
 (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status']);return 0 if caught else 1

if __name__=='__main__':raise SystemExit(main())
