#!/usr/bin/env python3
"""Build and qualify the shared core using explicit executable target matrices."""
import argparse,hashlib,json,os,re,subprocess,sys
from pathlib import Path
from report_results import check_vectors,stale_dependencies,sections
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def core_identity():
 result={}
 for triple in ['mc6809-unknown-none','mc6809-unknown-decb','mc6809-unknown-os9']:
  native=ROOT/'build/sysroot/lib/rustlib'/triple/'lib/libcore.rlib';record=json.loads(native.with_name('core-build.json').read_text())
  copies={'no_std':sha(native),'cache':sha(ROOT/'build/core'/triple/'libcore.rlib')}
  if not triple.endswith('none'):copies['std']=sha(ROOT/('build/std-os9' if triple.endswith('os9') else 'build/std')/'sysroot/lib/rustlib'/triple/'lib/libcore.rlib')
  if set(copies.values())!={record['artifact_sha256']}:raise ValueError('core artifacts differ: '+triple)
  if 'no_fp_fmt_parse' in record['command'] or not {'float-parse','float-format'}<=set(record['features']):raise ValueError('core configuration differs')
  for path,digest in record['source_sha256'].items():
   if sha(ROOT/path)!=digest:raise ValueError('core input changed: '+path)
  result[triple]=dict(copies=copies,fingerprint=record['fingerprint'],features=record['features'])
 return result

def audit(root,cases,identity):
 nm=ROOT/'.sources/mc6809/bin/llvm-nm'
 private=ROOT/'build/std-os9/sysroot/lib/rustlib/mc6809-unknown-os9/lib/libcoco_std_os9.a'
 if re.search(r'\s__cmpdf2$',subprocess.check_output([nm,'--defined-only',private],text=True),re.M):raise ValueError('stale std-only IEEE helper archive member survived')
 common=ROOT/'build/sysroot/lib/rustlib/mc6809-unknown-os9/lib/libcoco_builtins.a'
 if not re.search(r'\s__cmpdf2$',subprocess.check_output([nm,'--defined-only',common],text=True),re.M):raise ValueError('shared IEEE helper missing')
 matrix=[('rom',['core_parse32','core_parse64'],['2']),('decb',['core_parse32','core_parse64'],['0','2']),('nitros9-l2',list(cases),['0','2'])];rows=[]
 for profile,names,opts in matrix:
  target='os9' if profile=='nitros9-l2' else profile
  for name in names:
   case=cases[name]
   for opt in opts:
    f=root/profile/profile/name/('O'+opt)
    record=json.loads((f/'result.json').read_text())
    if record['status']!='PASS' or record.get('host')!='PASS':raise ValueError('unverified case: '+str(f))
    if json.loads((f/'vectors.json').read_text())!=case:raise ValueError('case configuration changed: '+name)
    if record['source_sha256']!=sha(ROOT/case['source']) or sha(f/'case.rs')!=record['source_sha256']:raise ValueError('source changed')
    if stale_dependencies(record):raise ValueError('native dependency changed')
    if record['compiler_llvm_sha256']!=sha(ROOT/'build/llvm/lib/libLLVM.so.24.0git'):raise ValueError('LLVM changed')
    triple='mc6809-unknown-'+('none' if target=='rom' else target)
    build_info=json.loads((f/'build-info.json').read_text())
    library='build/sysroot/lib/rustlib/'+triple+'/lib/'
    if build_info[library+'libcore.rlib']!=identity[triple]['copies']['no_std']:raise ValueError('executed core differs from shared artifact')
    if build_info[library+'libcompiler_builtins.rlib']!=sha(ROOT/library/'libcompiler_builtins.rlib'):raise ValueError('executed runtime support changed')
    if '#![no_std]' not in (f/'target.rs').read_text() or 'libstd.rlib' in (f/'link.log').read_text():raise ValueError('freestanding test linked std')
    adapter=record.get('panic_adapter',{})
    if adapter.get('opt')!='z' or adapter.get('source_sha256')!=sha(ROOT/'tests/adapters/core_panic_adapter.rs') or adapter.get('artifact_sha256')!=sha(f/'libcore_panic_adapter.rlib'):raise ValueError('panic adapter changed')
    if record.get('native_adapter_opt')!='z':raise ValueError('native adapter configuration changed')
    check_vectors(record['vectors'],case['vectors'])
    if opt=='0':
     ir=(f/'regression.ll').read_text();m=re.search(r'; regression::case::run\n(?:;[^\n]*\n)*define [^\n]* #(\d+)',ir)
     if not m or not re.search(r'^attributes #'+m[1]+r' = \{[^\n]*optnone',ir,re.M):raise ValueError('numerical O0 body lost optnone')
    binary=f/('test.rom' if target=='rom' else 'test.bin' if target=='decb' else 'test.os9')
    rows.append(dict(id=name,target=target,profile=profile,opt=opt,vectors=len(case['vectors']),artifact_sha256=sha(binary),source_sha256=record['source_sha256'],text_bytes=sections(f/'program.map').get('.text'),evidence=str(f)))
 if core_identity()!=identity:raise ValueError('core changed during qualification')
 return rows

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--no-build',action='store_true');p.add_argument('--audit-run',type=Path,help='reaudit an existing PASS run against current source, vectors and artifacts');p.add_argument('--jobs',type=int,default=2);a=p.parse_args();out=a.output.resolve()
 if out.exists():p.error('fresh output required')
 out.mkdir(parents=True);stages=[]
 def run(name,cmd):
  with (out/(name+'.log')).open('w') as log:r=subprocess.run(list(map(str,cmd)),cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
  stages.append(dict(name=name,status='PASS' if r.returncode==0 else 'FAIL',command=list(map(str,cmd))))
  (out/'summary.json').write_text(json.dumps(dict(status='RUNNING',stages=stages),indent=2)+'\n')
  if r.returncode:raise RuntimeError('failed stage: '+name)
  print(name,'PASS',flush=True)
 try:
  if not a.no_build and not a.audit_run:
   run('build-core',[sys.executable,'tools/build.py','--core-only'])
   for platform in ['decb','os9']:run('build-std-'+platform,[sys.executable,'tools/build_std.py','--platform',platform])
  identity=core_identity();cases={c['id']:c for c in json.loads((ROOT/'tests/core_float.json').read_text())}
  execution=out
  if a.audit_run:
   execution=a.audit_run.resolve()
   if json.loads((execution/'summary.json').read_text()).get('status')!='PASS':raise ValueError('reused run must already be PASS')
  else:
   common=[sys.executable,'tools/smoke.py','--manifest','tests/core_float.json','--jobs',a.jobs]
   run('rom',[*common,'--target','rom','--reuse-rom','--opt','2','--case','core_parse32','--case','core_parse64','--results-dir',out/'rom'])
   run('decb',[*common,'--target','decb','--case','core_parse32','--case','core_parse64','--results-dir',out/'decb'])
   run('nitros9-l2',[*common,'--target','os9','--os9-profile','nitros9-l2','--results-dir',out/'nitros9-l2'])
  rows=audit(execution,cases,identity)
  result=dict(status='PASS',execution_reused=bool(a.audit_run),execution_run=str(execution),stages=stages,core_identity=identity,results=rows,shared_ieee_helper_ownership_verified=True,verified_configurations=len(rows),verified_vectors=sum(r['vectors'] for r in rows),
   scope='Actual core-backed no_std binaries; same Rust bodies/explicit expected bits and formatting bytes on host and target; runtime inputs; O0 numerical body preserved with optnone',
   resource_limits=['Cartridge ROM stays 16 KiB: parsing qualified at O2; floating formatting exceeds that window','Standard Disk BASIC load region: parsing qualified at O0/O2 with separate size-optimized runtime adapters; complete floating formatting tested on CoCo 3 OS-9 Level 2 instead','No complete core/language coverage, arbitrary executable-fit guarantee or physical hardware qualification claimed'])
 except Exception as error:
  import traceback
  result=dict(status='FAIL',stages=stages,detail=traceback.format_exc())
 (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n');print(result['status']);return 0 if result['status']=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
