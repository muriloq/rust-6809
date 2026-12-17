#!/usr/bin/env python3
"""Requalify only fragmentation; strictly re-audit every unchanged v5 artifact."""
import argparse,json,subprocess,sys
from pathlib import Path
from test_no_std import ROOT,PROFILES,audit_smoke,sha
from test_alloc_stress import collect
from profile_alloc_stress import check_limits,check_vector_coverage


def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--base',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--jobs',type=int,default=4);a=p.parse_args()
 base=a.base.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 before=json.loads((base/'summary.json').read_text());old_evidence=json.loads((base/'execution-evidence.json').read_text())
 if before['status']not in ['MEASURED_AWAITING_LIMITS','PASS']or old_evidence['status']!='PASS':raise ValueError('incomplete positive base')
 changed={name for name,h in before['inputs'].items()if sha(ROOT/name)!=h}
 if changed!={'tests/alloc_stress/fragmentation.rs'}:raise ValueError('overlay permits exactly the fragmentation source change: '+str(changed))
 inputs={name:sha(ROOT/name)for name in before['inputs']};inputs[str(Path(__file__).resolve().relative_to(ROOT))]=sha(__file__)
 stages=[]
 def save(status,**extra):
  (out/'summary.json').write_text(json.dumps(dict(status=status,seed_count=before['seed_count'],grammar=before['grammar'],inputs=inputs,stages=stages,**extra),indent=2)+'\n')
 def stage(name,cmd):
  with(out/(name+'.log')).open('w')as log:subprocess.run(list(map(str,cmd)),cwd=ROOT,stdout=log,stderr=log,check=True,timeout=3600)
  stages.append(dict(name=name,status='PASS'));save('RUNNING');print(name,'PASS',flush=True)
 try:
  save('RUNNING')
  stage('units',[sys.executable,'-m','unittest','discover','-s','tests/unit'])
  stage('backend',[sys.executable,'tools/test_backend.py','--output',out/'backend'])
  stage('patch',[sys.executable,'tools/verify_backend_patch.py','--output',out/'patch.json'])
  replacement=[]
  for profile in PROFILES:
   folder=out/('replacement-'+profile)
   cmd=[sys.executable,'tools/smoke.py','--manifest','tests/alloc_stress.json','--case','alloc_fragmentation','--results-dir',folder,'--jobs',a.jobs,'--overflow-checks','on','--target','decb'if profile=='hdbdos'else'os9']
   cmd+=['--storage','hdbdos']if profile=='hdbdos'else['--os9-profile',profile]
   stage('replacement-'+profile,cmd)
   rs,_,_,_=audit_smoke(folder,ROOT/'tests/alloc_stress.json',['alloc_fragmentation'],profile);replacement+=rs
  # Build read-only views; original result JSON and binaries are not rewritten.
  for profile in PROFILES:
   view=out/('hand-'+profile);view.mkdir();rows=[]
   old_folder=base/('hand-'+profile);summaries=list(old_folder.glob('*-summary.json'))
   for row in json.loads(summaries[0].read_text()):
    candidate=(next(r for r in replacement if r['profile']==profile and r['opt']==row['optimization'])if row['id']=='alloc_fragmentation'else next(r for r in old_evidence['cases']if r['profile']==profile and r['id']==row['id']and r['opt']==row['optimization']))
    source=Path(candidate['evidence']);dest=view/source.parent.parent.name/row['id']/('O'+row['optimization']);dest.parent.mkdir(parents=True,exist_ok=True);dest.symlink_to(source,target_is_directory=True)
    rows.append(json.loads((source/'result.json').read_text()))
   (view/summaries[0].name).write_text(json.dumps(rows,indent=2)+'\n')
   (out/('generated-'+profile)).symlink_to(base/('generated-'+profile),target_is_directory=True)
  evidence,executions=collect(out,before['seed_count'],before['grammar'])
  sparse=dict(evidence,cases=replacement);(out/'fragment-evidence.json').write_text(json.dumps(sparse,indent=2)+'\n')
  stage('fragment-resources',[sys.executable,'tools/profile_alloc_stress.py','--evidence',out/'fragment-evidence.json','--output',out/'fragment-resources','--jobs',a.jobs])
  old_resource_root=Path(before['resource_root']);old_resources=json.loads((old_resource_root/'summary.json').read_text())
  new_resources=json.loads((out/'fragment-resources/summary.json').read_text())
  if old_resources['status']!='PASS'or new_resources['status']!='PASS'or old_resources['observer_sha256']!=new_resources['observer_sha256']:raise ValueError('resource observer/base changed')
  resource_root=out/'resources';resource_root.mkdir();resources=[]
  for record in evidence['cases']:
   identity={k:record[k]for k in ['id','profile','opt']};replace=record['id']=='alloc_fragmentation'
   pool=new_resources['results']if replace else old_resources['results'];row=next(r for r in pool if all(r[k]==v for k,v in identity.items()))
   if row['binary_sha256']!=record['binary_sha256']:raise ValueError('resource binary differs from audited executable')
   spec=json.loads((Path(record['evidence'])/'vectors.json').read_text());check_vector_coverage(row,spec)
   source_root=out/'fragment-resources'if replace else old_resource_root
   relative=Path(record['profile'])/record['id']/('O'+record['opt']);source=source_root/relative
   if json.loads((source/'resources.json').read_text())!=row:raise ValueError('resource aggregate/raw mismatch')
   for i,sample in enumerate(row['samples'],1):
    path=source/(f'vector-{i:03}.json'if record['profile']=='hdbdos'else f'vector-{i:03}/result.json')
    if json.loads(path.read_text())!=sample:raise ValueError('raw measured sample changed')
   dest=resource_root/relative;dest.parent.mkdir(parents=True,exist_ok=True);dest.symlink_to(source,target_is_directory=True);resources.append(row)
  merged=dict(new_resources,results=resources,retained_calibration=old_resources['calibration'],retained_resource_source=str(old_resource_root))
  (resource_root/'summary.json').write_text(json.dumps(merged,indent=2)+'\n')
  (out/'negative-oom').symlink_to(base/'negative-oom',target_is_directory=True)
  if json.loads((out/'negative-oom/summary.json').read_text())['status']!='PASS':raise ValueError('negative control missing')
  limits=ROOT/'tests/alloc_resource_limits_v5.json'
  if not limits.exists():stage('limits',[sys.executable,'tools/alloc_expanded_limits.py','--resources',resource_root/'summary.json','--previous-run','build/alloc-stress-qualified','--output',limits])
  policy=json.loads(limits.read_text());check_limits(resources,policy);negative=0
  for field in ['code_bytes','static_ram_bytes','peak_stack_bytes','peak_heap_bytes']:
   row=dict(resources[0]);key=row['profile']+'/'+row['id']+'/O'+row['opt'];row[field]=policy[key][field]+1
   try:check_limits([row],policy)
   except ValueError:negative+=1
   else:raise ValueError('resource excess missed')
  if any(sha(ROOT/n)!=h for n,h in inputs.items()):raise ValueError('inputs changed during overlay')
  save('PASS',configurations=len(evidence['cases']),target_executions=executions,profiled_executions=sum(len(r['samples'])for r in resources),resource_root=str(resource_root),resource_limits_path=str(limits),resource_limits_sha256=sha(limits),resource_limit_negative_controls=negative,pins=before['pins']if'pins'in before else json.loads((ROOT/'toolchain.lock.json').read_text()),baseline=before.get('baseline'),
   retained_from=str(base),rebuilt_configurations=len(replacement),retained_configurations=len(evidence['cases'])-len(replacement),new_functional_executions=sum(r['vectors']for r in replacement),new_profiled_executions=sum(len(r['samples'])for r in new_resources['results']))
  print('PASS overlay: all configurations audited; only changed fragmentation binaries rebuilt/measured',flush=True)
 except Exception:
  import traceback
  save('FAIL',detail=traceback.format_exc());raise
if __name__=='__main__':main()
