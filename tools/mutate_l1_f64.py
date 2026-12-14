#!/usr/bin/env python3
"""Check the compact parser oracle with an explicitly wrong private fneg helper."""
import argparse,json,subprocess,sys
from pathlib import Path
from native_cc import driver
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--case',choices=['float_parse64_l1','float_parse64_std_l1'],default='float_parse64_l1');p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if out.exists():p.error('fresh output required')
 out.mkdir(parents=True)
 # Same result-pointer ABI/register preservation as runtime/std_os9_float.S;
 # XOR $81 instead of $80 intentionally corrupts an exponent bit too.
 source=''' .text
 .globl __negdf2
__negdf2:
 pshs u,y,x
 leay 8,s
 lda ,y+
 eora #0x81
 sta ,x+
 ldb #7
1:
 lda ,y+
 sta ,x+
 decb
 bne 1b
 puls x,y,u,pc
'''
 asm=out/'wrong-neg.S';asm.write_text(source);obj=out/'wrong-neg.o'
 subprocess.run([driver('os9'),'-mcpu=mc6809','-c',asm,'-o',obj],check=True)
 spec=next(s for s in json.loads((ROOT/'tests/std/os9_l1.json').read_text()) if s['id']==a.case)
 spec['native_probes']=[str(obj)];manifest=out/'cases.json';manifest.write_text(json.dumps([spec],indent=2)+'\n')
 command=[sys.executable,'tools/test_std_os9.py','--manifest',str(manifest),'--profile','nitros9-l1','--opt','2','--jobs','1','--output',str(out/'execution')]
 with (out/'execution.log').open('w') as log:run=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=180)
 row=json.loads((out/'execution/nitros9-l1'/a.case/'O2/result.json').read_text())
 packet=bytes.fromhex(row.get('stderr_hex',''))
 decoded=None
 if packet.startswith(b'F64!'):
  if a.case=='float_parse64_std_l1':decoded=dict(vector=int(packet[4:8],16),actual_bits=packet[8:24].decode(),expected_bits=packet[24:40].decode())
  else:decoded=dict(vector=int.from_bytes(packet[4:6],'big'),actual_bits=packet[6:14].hex(),expected_bits=packet[14:22].hex())
 caught=run.returncode!=0 and row.get('host')=='PASS' and row.get('status')=='PANIC_OR_TRAP' and row.get('child_exit')==101 and row.get('completed') and decoded==dict(vector=1,actual_bits='8100000000000000',expected_bits='8000000000000000')
 report=dict(status='PASS' if caught else 'FAIL',mutation='native f64 sign helper XORs $81 instead of $80',source=source,
  unchanged_rust_source=spec['source'],observed=row,decoded_failure=decoded,oracle='all original explicit IEEE bit patterns; host unchanged')
 (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status']);return 0 if caught else 1
if __name__=='__main__':raise SystemExit(main())
