#!/usr/bin/env python3
"""Execute private-process atomics, deferred signals and Arc on NitrOS-9 I/II."""
import argparse,hashlib,json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--jobs',type=int,default=4);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);py=sys.executable;stages=[]
 def stage(name,command):
  start=time.monotonic()
  with(out/(name+'.log')).open('w')as log:r=subprocess.run(list(map(str,command)),cwd=ROOT,stdout=log,stderr=log,timeout=1500)
  stages.append(dict(name=name,status='PASS'if r.returncode==0 else'FAIL',seconds=time.monotonic()-start,command=list(map(str,command))))
  (out/'summary.json').write_text(json.dumps(dict(status='RUNNING'if r.returncode==0 else'FAIL',stages=stages),indent=2)+'\n');print(name,stages[-1]['status'],flush=True)
  if r.returncode:raise SystemExit(1)
 stage('unit',[py,'-m','unittest','discover','-s','tests/unit'])
 stage('host',[py,'tools/test_atomics_host.py','--output',out/'host'])
 for profile in ['nitros9-l1','nitros9-l2']:
  for name,manifest in [('execution','tests/os9_atomics.json'),('uninitialized','tests/os9_atomics_panic.json')]:
   stage(name+'-'+profile,[py,'tools/smoke.py','--manifest',manifest,'--target','os9','--os9-profile',profile,'--results-dir',out/(name+'-'+profile),'--jobs',a.jobs])
  stage('default-'+profile,[py,'tools/smoke.py','--manifest','tests/shared_services.json','--target','os9','--os9-profile',profile,'--results-dir',out/('default-'+profile),'--jobs',a.jobs])
 stage('mutation',[py,'tools/mutate_os9_atomics.py','--output',out/'mutation'])
 stage('cargo',[py,'tools/cargo_coco.py','--manifest-path','examples/atomics/Cargo.toml','--target','os9','--release','--output',out/'cargo'])
 from test_product_entries import os9_product
 product=out/'product';product.mkdir();result=os9_product(product,out/'cargo',expected=0,redirect_stdout='/dd/console',files={'console':b'COCO ATOMICS OK\r'})
 (product/'result.json').write_text(json.dumps(dict(status='PASS',verified=True,**result),indent=2)+'\n')
 from os9 import PROFILES
 sha_cache={}
 def sha(p):
  p=Path(p)
  if p not in sha_cache:sha_cache[p]=hashlib.sha256(p.read_bytes()).hexdigest()
  return sha_cache[p]
 configurations=0;executions=0;panics=0;details=[]
 for profile in ['nitros9-l1','nitros9-l2']:
  for name,manifest in [('execution','tests/os9_atomics.json'),('uninitialized','tests/os9_atomics_panic.json')]:
   specs={c['id']:c for c in json.loads((ROOT/manifest).read_text())};rows=json.loads((out/(name+'-'+profile)/(PROFILES[profile]['result_id']+'-summary.json')).read_text());assert len(rows)==len(specs)*2
   assert {(r['id'],r['optimization'])for r in rows}=={(id,opt)for id in specs for opt in ['0','2']}
   for row in rows:
    spec=specs[row['id']];assert row['status']=='PASS'and row['host']=='PASS'
    assert row['source_sha256']==sha(ROOT/spec.get('source','tests/cases/'+row['id']+'.rs'))
    for source,digest in row['dependency_sha256'].items():assert sha(ROOT/source)==digest,'stale '+source
    expected=spec['vectors'];factor=2 if spec.get('os9_relocation')else 1;assert len(row['vectors'])==len(expected)*factor
    for vector in row['vectors']:
     match=next(v for v in expected if v['input']==vector['input']);assert vector['verified']
     if name=='uninitialized':assert vector['status']=='PANIC_OR_TRAP'and vector['child_exit']==101 and vector['panic_handler_reached'];panics+=1
     else:assert vector['status']=='PASS'and vector['actual']==match['expected']
     executions+=1
    configurations+=1;details.append(dict(profile=profile,id=row['id'],opt=row['optimization'],executions=len(row['vectors'])))
 result=dict(status='PASS',scope='Single Rust context, private process data, deferred/coalescing F$Icpt signals; no hardware masking or kernel modifications',configurations=configurations,verified_target_executions=executions,verified_expected_panics=panics,cargo_product_verified=True,mutation_detected=True,stages=stages,results=details)
 (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
