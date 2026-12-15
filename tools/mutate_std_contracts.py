#!/usr/bin/env python3
"""Require guest detection of no-op chmod and corrupted binary reads."""
import argparse,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',required=True,type=Path);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);checks=[]
 specs=[json.loads((ROOT/'tests/std/os9_services.json').read_text())[0],json.loads((ROOT/'tests/std/behavior.json').read_text())[0]]
 mutations=[('coco_std_readonly','int __wrap_coco_std_readonly(int fd,int value){(void)fd;(void)value;return 0;}\n'),('coco_std_read','extern int __real_coco_std_read(int,void*,unsigned);int __wrap_coco_std_read(int fd,void*p,unsigned n){int out=__real_coco_std_read(fd,p,n);if(out>0)((unsigned char*)p)[0]^=1;return out;}\n')]
 for spec,(symbol,code)in zip(specs,mutations):
  folder=out/symbol;folder.mkdir();probe=folder/'mutant.c';probe.write_text(code)
  spec['native_probes']=[*spec.get('native_probes',[]),str(probe)];spec['native_link_args']=['-Wl,--wrap='+symbol]
  manifest=folder/'cases.json';manifest.write_text(json.dumps([spec],indent=2)+'\n')
  with(folder/'execution.log').open('w')as log:r=subprocess.run([sys.executable,str(ROOT/'tools/test_std_os9.py'),'--manifest',str(manifest),'--profile','nitros9-l2','--output',str(folder/'execution'),'--jobs','2'],cwd=ROOT,stdout=log,stderr=log,timeout=600)
  if r.returncode!=1:raise RuntimeError('mutation was not rejected')
  rows=json.loads((folder/'execution/summary.json').read_text())['results']
  if len(rows)!=2:raise RuntimeError('missing mutation configurations')
  for row in rows:
   if not(row['host']=='PASS'and row['status']=='PANIC_OR_TRAP'and row.get('child_exit')==101 and row.get('completed')):raise RuntimeError('mutation failed without verified guest assertion: '+str(row))
   checks.append(dict(symbol=symbol,id=row['id'],opt=row['opt'],detected=True,child_exit=101,completed=True))
 (out/'summary.json').write_text(json.dumps(dict(status='PASS',checks=checks),indent=2)+'\n');print('std contract mutation controls PASS')
if __name__=='__main__':main()
