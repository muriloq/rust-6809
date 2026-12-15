#!/usr/bin/env python3
"""Retain compiler barriers through scheduling; reject unsupported atomic fences."""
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
  bad=folder/'system-fence.ll';bad.write_text(source.read_text().replace('syncscope("singlethread") ',''))
  result=subprocess.run([str(llc),'-mcpu=mc6809','-O'+level,str(bad),'-o',str(folder/'unsupported.s')],capture_output=True,text=True)
  (folder/('unsupported-O'+level+'.log')).write_text(result.stderr)
  assert result.returncode!=0 and 'supports only singlethread compiler fences' in result.stderr
  rows.append(dict(opt=level,compiler_barriers=4,unsupported_system_fence_rejected=True))
 (folder/'summary.json').write_text(json.dumps(dict(status='PASS',checks=rows),indent=2)+'\n')
 return rows
if __name__=='__main__':
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();check(a.output);print('compiler fences PASS')
