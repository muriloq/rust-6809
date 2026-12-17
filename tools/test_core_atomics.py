#!/usr/bin/env python3
"""Check MC6809 core-atomic lowering without running unrelated FP tests."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--output',type=Path,default=ROOT/'build/core-atomic-backend-tests')
    p.add_argument('--execute',action='store_true',help='also run the shared host/DECB XRoar case at O0/O2; requires XROAR')
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    source=ROOT/'tests/compiler/atomic-lowerings.ll'
    for level in ('0','2'):
        asm=out/f'atomic-O{level}.s'
        subprocess.run([ROOT/'build/llvm/bin/llc','-mcpu=mc6809','-O'+level,
                        '-verify-machineinstrs','-filetype=asm',source,'-o',asm],check=True)
        text=asm.read_text()
        required={f'__atomic_{op}_{width}' for width in ('1','2')
                  for op in ('load','store','exchange','compare_exchange','fetch_add',
                             'fetch_sub','fetch_and','fetch_or','fetch_xor','fetch_nand')}
        missing=sorted(sym for sym in required if sym not in text)
        if missing:raise AssertionError(f'O{level} missing software atomic lowerings: {missing}')
        if re.search(r'\b(?:ldq|stq|band|bor|beor|tfm|addr|adcr|subr|eorr)\b',text,re.I):
            raise AssertionError('emitted 6309-only opcode')
    if a.execute:
        if not os.environ.get('XROAR'):
            raise RuntimeError('--execute requires XROAR to name the configured emulator')
        env=dict(os.environ,RUSTC_BOOTSTRAP='1')
        llvm=str(ROOT/'build/llvm/lib')
        env['LD_LIBRARY_PATH']=llvm+os.pathsep+env.get('LD_LIBRARY_PATH','')
        for level in ('0','2'):
            runs=[
                ('execute-O'+level,ROOT/'tests/no_std_api_execution.json',
                 'combo_api_core_atomics',6),
                ('execute-irq-O'+level,ROOT/'tests/no_std_api_irq.json',
                 'core_atomic_irq_interleave',3),
            ]
            for name,manifest,case,count in runs:
                folder=out/name
                subprocess.run([sys.executable,ROOT/'tools/smoke.py','--manifest',manifest,
                                '--case',case,'--target','decb','--storage','hdbdos',
                                '--opt',level,'--overflow-checks','on','--results-dir',folder],
                               cwd=ROOT,env=env,check=True,timeout=1800)
                result=folder/('decb/'+case+'/O'+level)/'result.json'
                data=json.loads(result.read_text())
                if data.get('status')!='PASS' or len(data.get('vectors',[]))!=count or not all(v.get('verified') for v in data['vectors']):
                    raise AssertionError(f'unverified DECB execution {case} at O{level}')
    print('PASS: native atomics, IRQ interleaving, and system/singlethread fences at O0/O2')

if __name__=='__main__':main()
