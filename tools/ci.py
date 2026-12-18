#!/usr/bin/env python3
"""Reproducible local/CI entry point; retain per-stage logs and failure status."""
import argparse,json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('mode',choices=['quick','smoke','full','audit']);p.add_argument('--output',type=Path,required=True);p.add_argument('--campaign',type=Path,help='audit retained full-campaign evidence without recompiling unchanged executables');p.add_argument('--memory-run',type=Path,help='explicit corrected memory measurement campaign; original evidence is preserved');p.add_argument('--reuse-unified-core',type=Path,help='reaudit an unchanged PASS core execution instead of running its 556 vectors again');p.add_argument('--jobs',type=int,default=4);a=p.parse_args()
 out=a.output.resolve()
 if out.exists():p.error('fresh output directory required')
 out.mkdir(parents=True);rows=[];py=sys.executable
 env=dict(os.environ,RUSTC_BOOTSTRAP='1',RUSTC=str(ROOT/'.tools/bootstrap/bin/rustc'),RUSTDOC=str(ROOT/'.tools/bootstrap/bin/rustdoc'),RUSTFLAGS='-Zunstable-options')
 def persist(final=False):
  state=('PASS' if all(r['status']=='PASS' for r in rows) else 'FAIL') if final else 'RUNNING'
  (out/'summary.json').write_text(json.dumps(dict(mode=a.mode,status=state,stages=rows),indent=2)+'\n')
 def finish(ok):
  persist(final=True);return 0 if ok else 1
 def stage(name,cmd,timeout=3600):
  t=time.monotonic();row=dict(name=name,command=list(map(str,cmd)),timeout=timeout,status='RUNNING');rows.append(row);persist()
  try:
   with (out/(name+'.log')).open('w') as log:r=subprocess.run(row['command'],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=timeout)
   row.update(status='PASS' if r.returncode==0 else 'FAIL',returncode=r.returncode)
  except subprocess.TimeoutExpired:row['status']='TIMEOUT'
  row['wall_seconds']=time.monotonic()-t
  persist()
  print(name,row['status'],flush=True)
  return row['status']=='PASS'
 ok=stage('unit',[py,'-m','unittest','discover','-s','tests/unit'],300)
 ok=stage('arena',[ROOT/'.tools/bootstrap/bin/cargo','test','--manifest-path','crates/coco-runtime/Cargo.toml','--features','alloc,swap','--offline'],300) and ok
 if a.mode=='quick':
  ok=stage('libraries-host',[py,'tools/test_libraries.py','--host-only','--output',out/'libraries-host'],600) and ok
  return finish(ok)
 if not ok:return finish(False)
 if a.mode=='audit':
  if not a.campaign:p.error('--campaign is required for audit')
  previous=a.campaign.resolve();q=previous/'qualification'
  ok=stage('backend',[py,'tools/test_backend.py','--output',out/'backend']) and ok
  for name in ['decb','hdbdos','os9']:
   tool='tools/report_std_os9.py' if name=='os9' else 'tools/report_std.py'
   ok=stage('audit-'+name,[py,tool,q/('std-'+name),'--output',out/('std-'+name+'-report.json')]) and ok
   ok=stage('audit-differential-'+name,[py,tool,previous/'differential'/name,'--output',out/('differential-'+name+'-report.json')]) and ok
  if (q/'std-os9-l1-small').exists():ok=stage('audit-os9-l1-small',[py,'tools/report_l1_std.py',q/'std-os9-l1-small','--output',out/'os9-l1-small-report.json']) and ok
  ok=stage('audit-memory',[py,'tools/report_std_memory.py',a.memory_run.resolve() if a.memory_run else q/'std-memory','--output',out/'std-memory-report.json']) and ok
  ok=stage('audit-kernels',[py,'tools/report_benchmarks.py',q/'benchmark-kernels']) and ok
  for suite in ['smoke','panic']:
   cmd=[py,'tools/report_results.py','--target','rom','--results-dir',q/('rom-'+suite),'--output',out/('rom-'+suite+'-report.json')]
   if suite=='panic':cmd+=['--suite','panic']
   ok=stage('audit-rom-'+suite,cmd) and ok
  ok=stage('audit-parser',[py,'tools/report_os9_parser.py',q/'parser-profile','--output',out/'parser-report.json']) and ok
  # Re-run the small destructive control only in its private archive/sysroot.
  ok=stage('div10-mutation',[py,'tools/mutate_div10.py','--output',out/'div10-mutation']) and ok
  return finish(ok)
 if a.mode=='full':
  ok=stage('qualification',[py,'tools/qualify_std_release.py','--output',out/'qualification','--jobs',a.jobs],14400) and ok
  ok=stage('differential',[py,'tools/differential_std.py','--output',out/'differential','--jobs',a.jobs],7200) and ok
 else:
  ok=stage('backend',[py,'tools/test_backend.py','--output',out/'backend']) and ok
  if not stage('build-core',[py,'tools/build.py','--core-only']):return finish(False)
  for platform in ['decb','os9']:ok=stage('build-'+platform,[py,'tools/build_std.py','--platform',platform]) and ok
  small=stage('std-os9-l1-small',[py,'tools/test_std_os9.py','--manifest','tests/std/os9_l1.json','--profile','nitros9-l1','--output',out/'os9-l1-small','--jobs',a.jobs])
  ok=small and ok
  if small:ok=stage('audit-os9-l1-small',[py,'tools/report_l1_std.py',out/'os9-l1-small','--output',out/'os9-l1-small-report.json']) and ok
  ok=stage('l1-f64-mutation',[py,'tools/mutate_l1_f64.py','--output',out/'l1-f64-mutation']) and ok
  ok=stage('std-l1-f64-mutation',[py,'tools/mutate_l1_f64.py','--case','float_parse64_std_l1','--output',out/'std-l1-f64-mutation']) and ok
  diagnostic=stage('std-l1-f64-diagnostic',[py,'tools/test_std_os9.py','--manifest','tests/std/os9_l1_panic.json','--profile','nitros9-l1','--output',out/'std-l1-f64-diagnostic','--jobs',a.jobs])
  ok=diagnostic and ok
  if diagnostic:ok=stage('audit-std-l1-f64-diagnostic',[py,'tools/report_std_os9.py',out/'std-l1-f64-diagnostic','--output',out/'std-l1-f64-diagnostic-report.json']) and ok
  cases=['main_vec','arith_u64_div10','combo_seed_1_k75']
  for storage in ['decb','hdbdos']:
   good=stage('std-'+storage,[py,'tools/test_std.py','--output',out/storage,'--storage',storage,'--cases',*cases,'--jobs',a.jobs])
   ok=good and ok
   if good:ok=stage('audit-'+storage,[py,'tools/report_std.py',out/storage,'--output',out/(storage+'-report.json')]) and ok
  good=stage('std-os9',[py,'tools/test_std_os9.py','--output',out/'os9','--profile','nitros9-l2','tandy-l2','tandy-l2-beta','tandy-windowing','--cases',*cases,'--jobs',a.jobs])
  ok=good and ok
  if good:ok=stage('audit-os9',[py,'tools/report_std_os9.py',out/'os9','--output',out/'os9-report.json']) and ok
  ok=stage('unified-core',[py,'tools/test_unified_core.py','--no-build','--output',out/'unified-core','--jobs',a.jobs,*(['--audit-run',a.reuse_unified_core]if a.reuse_unified_core else[])]) and ok
 if ok:
  ok=stage('std-contracts',[py,'tools/test_std_contracts.py','--output',out/'std-contracts','--jobs',a.jobs],3600)
 if ok:
  ok=stage('std-api',[py,'tools/std_api_inventory.py','--output',out/'std-api','--baseline','tools/api/baseline.json','--execution-evidence',out/'std-contracts/execution-evidence.json','--jobs',a.jobs],600)
 if ok:
  ok=stage('stdin',[py,'tools/test_stdin.py','--output',out/'stdin','--jobs',a.jobs],3600)
 if ok:
  ok=stage('firmware-drivers',[py,'tools/test_interrupts.py','--output',out/'firmware-drivers','--jobs',a.jobs],3600)
 if ok:
  ok=stage('all-ram',[py,'tools/test_all_ram.py','--output',out/'all-ram'],3600)
 if ok:
  ok=stage('libraries',[py,'tools/test_libraries.py','--output',out/'libraries','--jobs',a.jobs],14400)
 if ok:
  ok=stage('library-docs',[py,'tools/check_library_docs.py'],300)
 return finish(ok)

if __name__=='__main__':raise SystemExit(main())
