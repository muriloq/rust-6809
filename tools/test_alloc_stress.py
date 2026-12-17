#!/usr/bin/env python3
"""OOM/reuse, collection differential generation and measured resource gates."""
import argparse,json,os,re,subprocess,sys,time,traceback
from pathlib import Path
from test_no_std import ROOT,PROFILES,audit_smoke,sha
from no_std_api_baseline import reaudit
from profile_alloc_stress import check_limits,check_vector_coverage
from alloc_stress_models import INPUTS
from differential_alloc import generate,render,evaluate

LLVM_LIBRARY=Path(os.environ.get('COCO_LLVM_LIBRARY',ROOT/'build/llvm/lib/libLLVM.so.24.0git')).resolve()

def audit_driver(rs):
 for row in rs:
  ir=(Path(row['evidence'])/'regression.ll').read_text()
  if not re.search(r'call[^\n]*8exercise[^\n]*i16[^,\n]*%',ir):raise ValueError('runtime-input call eliminated '+row['id'])
  if row['opt']=='0':
   body=re.search(r'define [^\n]*@[^ (]*8exercise\([^\n]* #(\d+)',ir)
   if not body or not re.search(r'^attributes #'+body[1]+r' = \{[^\n]*optnone',ir,re.M):raise ValueError('O0 driver optimized')
  if row['id']=='alloc_oom_exhaust'and 'store volatile ptr'not in ir:raise ValueError('raw allocation pointer barrier lost')
  if row['id'].startswith('alloc_generated_')and row['opt']=='2':
   if not re.search(r'call[^\n]*3mix',ir):raise ValueError('generated nested call eliminated')


def collect(out,seeds,grammar=5):
 records=[];sources={};vectors=0
 for profile in PROFILES:
  rs,ss,vs,ps=audit_smoke(out/('hand-'+profile),ROOT/'tests/alloc_stress.json',None,profile)
  if ps:raise ValueError('unexpected panic')
  audit_driver(rs);records+=rs;sources.update(ss);vectors+=vs
  campaign=out/('generated-'+profile);summary=json.loads((campaign/'summary.json').read_text())
  if summary['status']!='PASS'or summary['seed_count']!=seeds or summary['unique_source_bodies']!=seeds or summary['grammar']!=grammar:raise ValueError('incomplete generated matrix')
  if {r['seed']for r in summary['seeds']}!=set(range(seeds)):raise ValueError('wrong generated seeds')
  for seed in summary['seeds']:
   folder=Path(seed['folder']);program=generate(seed['seed'],version=grammar)
   if json.loads((folder/'program.json').read_text())!=program or (folder/'generated.rs').read_text()!=render(program):raise ValueError('generated program changed')
   spec=json.loads((folder/'cases.json').read_text())[0]
   if spec['vectors']!=[dict(input=v,expected=evaluate(program,*v))for v in INPUTS]:raise ValueError('generated expected vectors changed')
   rs,ss,vs,ps=audit_smoke(folder/'results',folder/'cases.json',None,profile)
   if ps:raise ValueError('unexpected generated panic')
   audit_driver(rs);records+=rs;sources.update(ss);vectors+=vs
 evidence=dict(status='PASS',cases=records,source_sha256=sources,llvm_sha256=sha(LLVM_LIBRARY))
 (out/'execution-evidence.json').write_text(json.dumps(evidence,indent=2)+'\n')
 return evidence,vectors


def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--jobs',type=int,default=4);p.add_argument('--seed-count',type=int,default=32);p.add_argument('--grammar',type=int,choices=[4,5],default=5)
 p.add_argument('--resume',action='store_true');p.add_argument('--audit-update',action='store_true',help='with resume, allow only observer/checker changes; remeasure resources and reaudit compiled binaries');p.add_argument('--baseline',type=Path);p.add_argument('--limits',type=Path,default=ROOT/'tests/alloc_resource_limits_v5.json');a=p.parse_args()
 if a.jobs<1 or a.seed_count<1:p.error('positive jobs/seed count required')
 if a.audit_update and not a.resume:p.error('--audit-update requires --resume')
 out=a.output.resolve();out.mkdir(parents=True,exist_ok=a.resume);state=out/'summary.json'
 inputs=[Path(__file__),ROOT/'tools/alloc_stress_models.py',ROOT/'tools/differential_alloc.py',ROOT/'tools/profile_alloc_stress.py',ROOT/'tools/alloc_stack_frames.py',ROOT/'tools/mutate_alloc_stress.py',ROOT/'tools/smoke.py',ROOT/'tests/unit/test_alloc_stress_campaign.py',ROOT/'tests/alloc_stress.json',ROOT/'tests/adapters/alloc_verifier.rs',ROOT/'tests/adapters/alloc_resource.c',ROOT/'tests/adapters/std_resource.S',LLVM_LIBRARY]
 inputs+=list((ROOT/'tests/alloc_stress').glob('*.rs'))
 inputs += [ROOT/'tests/alloc_grammar4_reference.json',ROOT/'tests/alloc_grammar5_vectors.json',ROOT/'tests/unit/test_alloc_expanded_policy.py',ROOT/'tools/alloc_expanded_limits.py',ROOT/'tools/alloc_resource_limits.py']
 inputs += [ROOT/'tools/setup_stack_profiler.py',ROOT/'patches/xroar-stack-profiler.patch',ROOT/'.tools/xroar-stack/bin/xroar']
 frozen={str(p.resolve().relative_to(ROOT)):sha(p)for p in inputs}
 previous=json.loads(state.read_text())if a.resume else {}
 if previous:
  changed={name for name in set(previous['inputs'])|set(frozen)if previous['inputs'].get(name)!=frozen.get(name)}
  allowed={'tools/test_alloc_stress.py','tools/differential_alloc.py','tools/profile_alloc_stress.py','tools/setup_stack_profiler.py','patches/xroar-stack-profiler.patch','.tools/xroar-stack/bin/xroar','tests/unit/test_alloc_stress_campaign.py'}
  if (previous['seed_count']!=a.seed_count or previous.get('grammar',4)!=a.grammar) or changed and (not a.audit_update or not changed<=allowed):raise ValueError('codegen/campaign inputs changed; use fresh output: '+str(sorted(changed)))
  (out/('previous-summary-'+str(time.time_ns())+'.json')).write_text(state.read_text())
 resource_root=Path(previous.get('resource_root',out/'resources'))
 if a.audit_update and resource_root.exists():resource_root=out/('resources-audit-'+str(time.time_ns()))
 stages=[]
 def persist(status,**kw):state.write_text(json.dumps(dict(status=status,seed_count=a.seed_count,grammar=a.grammar,inputs=frozen,resource_root=str(resource_root),stages=stages,**kw),indent=2)+'\n')
 def stage(name,cmd,success=None):
  if a.resume and success and success.exists():
   report=json.loads(success.read_text())
   if report.get('status')=='PASS':
    stages.append(dict(name=name,status='REAUDIT_REQUIRED',retained=True));persist('RUNNING');return
  start=time.monotonic();record=dict(name=name,command=list(map(str,cmd)),status='RUNNING');stages.append(record);persist('RUNNING')
  with(out/(name+'.log')).open('w')as log:r=subprocess.run(record['command'],cwd=ROOT,stdout=log,stderr=log,timeout=7200)
  record.update(status='PASS'if r.returncode==0 else'FAIL',seconds=time.monotonic()-start,exit=r.returncode);persist('RUNNING');print(name,record['status'],flush=True)
  if r.returncode:raise RuntimeError(name+' failed; artifacts retained')
 try:
  stage('units',[sys.executable,'-m','unittest','discover','-s','tests/unit'])
  stage('patch',[sys.executable,'tools/verify_backend_patch.py','--output',out/'patch.json'])
  stage('backend',[sys.executable,'tools/test_backend.py','--output',out/'backend'])
  for profile in PROFILES:
   folder=out/('hand-'+profile)
   if not(a.resume and list(folder.glob('*-summary.json'))):
    cmd=[sys.executable,'tools/smoke.py','--manifest','tests/alloc_stress.json','--results-dir',folder,'--jobs',a.jobs,'--overflow-checks','on','--target','decb'if profile=='hdbdos'else'os9']
    cmd+=['--storage','hdbdos']if profile=='hdbdos'else['--os9-profile',profile]
    for spec in json.loads((ROOT/'tests/alloc_stress.json').read_text()):cmd+=['--case',spec['id']]
    stage('hand-'+profile,cmd)
   stage('generated-'+profile,[sys.executable,'tools/differential_alloc.py','--output',out/('generated-'+profile),'--profile',profile,'--seed-count',a.seed_count,'--grammar',a.grammar,'--jobs',a.jobs],out/('generated-'+profile)/'summary.json')
  evidence,vectors=collect(out,a.seed_count,a.grammar)
  baseline=reaudit(a.baseline.resolve())[0]if a.baseline else None
  stage('negative-oom',[sys.executable,'tools/mutate_alloc_stress.py','--output',out/'negative-oom'],out/'negative-oom/summary.json')
  stage('resources',[sys.executable,'tools/profile_alloc_stress.py','--evidence',out/'execution-evidence.json','--output',resource_root,'--jobs',a.jobs],resource_root/'summary.json')
  resource=json.loads((resource_root/'summary.json').read_text());rows=resource['results']
  expected={(r['profile'],r['id'],r['opt'],r['binary_sha256'])for r in evidence['cases']}
  if resource['status']!='PASS'or len(rows)!=len(expected)or {(r['profile'],r['id'],r['opt'],r['binary_sha256'])for r in rows}!=expected:raise ValueError('resource matrix differs from executed binaries')
  for row in rows:
   case=next(r for r in evidence['cases']if all(r[k]==row[k]for k in ['id','profile','opt']))
   spec=json.loads((Path(case['evidence'])/'vectors.json').read_text())
   check_vector_coverage(row,spec)
  profiled_executions=sum(len(r['samples'])for r in rows)
  if any(sha(ROOT/n)!=h for n,h in frozen.items()):raise ValueError('inputs changed during campaign')
  if not a.limits.exists():
   persist('MEASURED_AWAITING_LIMITS',configurations=len(evidence['cases']),target_executions=vectors,profiled_executions=profiled_executions,baseline=baseline)
   print('Measured. Review resources and establish limits:',a.limits,flush=True);return 2
  limits=json.loads(a.limits.read_text());check_limits(rows,limits)
  # Every resource ceiling must reject an excess in an independently copied report.
  mutations=0
  for field in ['code_bytes','static_ram_bytes','peak_stack_bytes','peak_heap_bytes']:
   row=dict(rows[0]);key=row['profile']+'/'+row['id']+'/O'+row['opt'];row[field]=limits[key][field]+1
   try:check_limits([row],limits)
   except ValueError:mutations+=1
   else:raise ValueError('resource oracle missed '+field)
  for stage_row in stages:
   if stage_row['status']=='REAUDIT_REQUIRED':stage_row['status']='PASS_RETAINED'
  persist('PASS',configurations=len(evidence['cases']),target_executions=vectors,profiled_executions=profiled_executions,baseline=baseline,resource_limits_path=str(a.limits.resolve()),resource_limits_sha256=sha(a.limits),resource_limit_negative_controls=mutations,
   pins=json.loads((ROOT/'toolchain.lock.json').read_text()))
  print('PASS',len(evidence['cases']),'configurations /',vectors,'functional executions /',profiled_executions,'profiled executions',flush=True);return 0
 except Exception:
  persist('FAIL',detail=traceback.format_exc());print(traceback.format_exc(),flush=True);return 1
if __name__=='__main__':raise SystemExit(main())
