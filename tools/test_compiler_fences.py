#!/usr/bin/env python3
"""Retain single-thread and 6809 IRQ-serialized system fences as barriers."""
import argparse,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def check(folder):
 folder.mkdir(parents=True,exist_ok=True)
 source=ROOT/'tests/compiler/compiler-fence.ll';llc=ROOT/'build/llvm/bin/llc'
 rows=[]
 for level in ['0','2']:
  mir=folder/('fence-O'+level+'.mir')
  cmd=[str(llc),'-mcpu=mc6809','-O'+level,'-verify-machineinstrs','-stop-after=instruction-select',str(source),'-o',str(mir)]
  with (folder/('selection-O'+level+'.log')).open('w')as log:subprocess.run(cmd,check=True,stdout=log,stderr=log)
  body=mir.read_text().split('body:',1)[1]
  assert body.count('MEMBARRIER')==4,'compiler barrier lost before scheduling'
  with (folder/('object-O'+level+'.log')).open('w')as log:subprocess.run([str(llc),'-mcpu=mc6809','-O'+level,'-verify-machineinstrs','-filetype=obj',str(source),'-o',str(folder/('fence-O'+level+'.o'))],check=True,stdout=log,stderr=log)
  system=folder/'system-fence.ll';system.write_text(source.read_text().replace('syncscope("singlethread") ',''))
  system_mir=folder/('system-fence-O'+level+'.mir')
  with (folder/('system-fence-O'+level+'.log')).open('w')as log:
   subprocess.run([str(llc),'-mcpu=mc6809','-O'+level,'-verify-machineinstrs','-stop-after=instruction-select',str(system),'-o',str(system_mir)],check=True,stdout=log,stderr=log)
  system_body=system_mir.read_text().split('body:',1)[1]
  assert system_body.count('MEMBARRIER')==4,'6809 system fence did not remain an ordering barrier'
  rows.append(dict(opt=level,compiler_barriers=4,system_fences_serialized_by_irq_masking=True))
 (folder/'summary.json').write_text(json.dumps(dict(status='PASS',checks=rows),indent=2)+'\n')
 return rows
if __name__=='__main__':
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();check(a.output);print('compiler fences PASS')
