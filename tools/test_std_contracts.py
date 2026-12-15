#!/usr/bin/env python3
"""Run std behavioral contracts on BASIC/HDB-DOS and five OS-9 kernels."""
import argparse,hashlib,json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',required=True,type=Path);p.add_argument('--jobs',default=4,type=int);a=p.parse_args()
 out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);rows=[];evidence=[];py=sys.executable
 def stage(name,command):
  start=time.monotonic()
  try:
   with(out/(name+'.log')).open('w')as log:r=subprocess.run(list(map(str,command)),cwd=ROOT,stdout=log,stderr=log,timeout=1200)
   status='PASS'if r.returncode==0 else'FAIL'
  except subprocess.TimeoutExpired:status='TIMEOUT'
  rows.append(dict(name=name,status=status,seconds=time.monotonic()-start,command=list(map(str,command))))
  (out/'summary.json').write_text(json.dumps(dict(status='RUNNING'if status=='PASS'else'FAIL',stages=rows),indent=2)+'\n');print(name,status,flush=True)
  if status!='PASS':raise SystemExit(1)
 for storage in ['decb','hdbdos']:
  stage(storage,[py,'tools/test_std.py','--manifest','tests/std/behavior.json','--storage',storage,'--output',out/storage,'--jobs',a.jobs])
  stage('audit-'+storage,[py,'tools/report_std.py',out/storage,'--output',out/(storage+'-report.json')])
 profiles=['nitros9-l1','nitros9-l2','tandy-l2','tandy-l2-beta','tandy-windowing']
 for name,manifest in [('behavior-os9','tests/std/behavior.json'),('services-os9','tests/std/os9_services.json')]:
  stage(name,[py,'tools/test_std_os9.py','--manifest',manifest,'--profile',*profiles,'--output',out/name,'--jobs',a.jobs])
  stage('audit-'+name,[py,'tools/report_std_os9.py',out/name,'--output',out/(name+'-report.json')])
 stage('mutations',[py,'tools/mutate_std_contracts.py','--output',out/'mutations'])
 for name in ['decb','hdbdos','behavior-os9','services-os9']:
  summary=json.loads((out/name/'summary.json').read_text());specs={s['id']:s for s in json.loads((out/name/'cases.json').read_text())}
  for row in summary['results']:
   if not(row['verified']and row['host']=='PASS'):raise RuntimeError('unverified behavior result')
   spec=specs[row['id']];source=ROOT/spec['source']
   if sha(source)!=row['source_sha256']:raise RuntimeError('source changed after execution')
   evidence.append(dict(platform='os9'if name.endswith('os9')else'decb',storage=name,profile=row.get('profile',name),id=row['id'],opt=row['opt'],source=spec['source'],source_sha256=sha(source),case_sha256=hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest(),verified=True,result_summary=str(out/name/'summary.json'),summary_sha256=sha(out/name/'summary.json'),audit_report=str(out/(name+'-report.json')),audit_sha256=sha(out/(name+'-report.json'))))
 result=dict(status='PASS',scope='Verified bounded cases; not complete API or implementation coverage',stages=rows,verified_configurations=len(evidence))
 (out/'execution-evidence.json').write_text(json.dumps(dict(status='PASS',checks=evidence),indent=2)+'\n');(out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
