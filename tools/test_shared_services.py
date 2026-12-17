#!/usr/bin/env python3
"""Qualify shared no_std/std services on 64 KiB BASIC/HDB-DOS and OS-9 I/II."""
import argparse,json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--jobs',type=int,default=4);p.add_argument('--reuse-build',action='store_true',help='use installed sysroots; execution remains fresh');p.add_argument('--resume',action='store_true',help='reuse completed execution stages; rerun unit/backend and source/result audits');a=p.parse_args()
 out=a.output.resolve();out.mkdir(parents=True,exist_ok=a.resume);rows=[];py=sys.executable
 if a.resume and not a.reuse_build:p.error('--resume requires --reuse-build')
 previous={r['name']:r for r in json.loads((out/'summary.json').read_text())['stages']}if a.resume else {}
 if a.resume:(out/('previous-summary-'+str(time.time_ns())+'.json')).write_text((out/'summary.json').read_text())
 def stage(name,command):
  prior=previous.get(name)
  if name.startswith(('runtime-','std-','legacy-','mutation')) and prior and prior['status']=='PASS'and prior['command']==list(map(str,command)):
   rows.append({**prior,'reused_execution':True});print(name,'REUSE (audited below)',flush=True);return
  if (out/(name+'.log')).exists():(out/(name+'.log')).rename(out/(name+'-previous-'+str(time.time_ns())+'.log'))
  start=time.monotonic()
  with(out/(name+'.log')).open('w')as log:
   try:r=subprocess.run(list(map(str,command)),cwd=ROOT,stdout=log,stderr=log,timeout=1800);status='PASS'if r.returncode==0 else'FAIL'
   except subprocess.TimeoutExpired:status='TIMEOUT'
  rows.append(dict(name=name,status=status,seconds=time.monotonic()-start,command=list(map(str,command))))
  (out/'summary.json').write_text(json.dumps(dict(status='RUNNING'if status=='PASS'else'FAIL',stages=rows),indent=2)+'\n');print(name,status,flush=True)
  if status!='PASS':raise SystemExit(1)
 if not a.reuse_build:
  for platform in ['decb','os9']:
   stage('build-'+platform,[py,'tools/build.py','--core-only','--target',platform])
   stage('std-build-'+platform,[py,'tools/build_std.py','--platform',platform])
 stage('unit',[py,'-m','unittest','discover','-s','tests/unit'])
 stage('backend',[py,'tools/test_backend.py','--output',out/'backend'])
 for storage in ['decb','hdbdos']:
  stage('runtime-'+storage,[py,'tools/smoke.py','--manifest','tests/shared_services.json','--target','decb','--storage',storage,'--results-dir',out/('runtime-'+storage),'--jobs',a.jobs])
  stage('std-'+storage,[py,'tools/test_std.py','--manifest','tests/std/behavior.json','--storage',storage,'--output',out/('std-'+storage),'--jobs',a.jobs])
  stage('audit-'+storage,[py,'tools/report_std.py',out/('std-'+storage),'--output',out/(storage+'-audit.json')])
 for profile in ['nitros9-l1','nitros9-l2']:
  stage('runtime-'+profile,[py,'tools/smoke.py','--manifest','tests/shared_services.json','--target','os9','--os9-profile',profile,'--results-dir',out/('runtime-'+profile),'--jobs',a.jobs])
 for name,manifest in [('behavior','tests/std/behavior.json'),('context','tests/std/os9_services.json')]:
  stage('std-os9-'+name,[py,'tools/test_std_os9.py','--manifest',manifest,'--profile','nitros9-l1','nitros9-l2','--output',out/('std-os9-'+name),'--jobs',a.jobs])
  stage('audit-os9-'+name,[py,'tools/report_std_os9.py',out/('std-os9-'+name),'--output',out/('os9-'+name+'-audit.json')])
 # Existing no_std service cases stay enabled; ROM and Level III are outside
 # this increment's requested qualification scope.
 for target,profile in [('decb',None),('os9','nitros9-l1'),('os9','nitros9-l2')]:
  name='legacy-'+(profile or target)
  cmd=[py,'tools/smoke.py','--manifest','tests/services.json','--target',target,'--results-dir',out/name,'--jobs',a.jobs]
  if profile:cmd+=['--os9-profile',profile]
  stage(name,cmd)
 stage('mutation',[py,'tools/mutate_shared_services.py','--output',out/'mutation'])
 stage('api',[py,'tools/std_api_inventory.py','--output',out/'api','--baseline','tools/api/baseline.json','--jobs',a.jobs])
 stage('audit',[py,'tools/report_shared_services.py',out,'--output',out/'audit.json'])
 (out/'summary.json').write_text(json.dumps(dict(status='PASS',scope='HDB-DOS/DECB, NitrOS-9 I/II; ROM and III excluded',stages=rows),indent=2)+'\n')
if __name__=='__main__':main()
