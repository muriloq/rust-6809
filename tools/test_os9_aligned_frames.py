#!/usr/bin/env python3
"""Qualify the single-index aligned-frame fix with old-backend control if given."""
import argparse,hashlib,json,os,re,resource,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--jobs',type=int,default=4);p.add_argument('--before-llc',type=Path);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);py=sys.executable;rows=[]
 def stage(name,command):
  start=time.monotonic()
  with(out/(name+'.log')).open('w')as log:r=subprocess.run(list(map(str,command)),cwd=ROOT,stdout=log,stderr=log,timeout=1500)
  rows.append(dict(name=name,status='PASS'if r.returncode==0 else'FAIL',seconds=time.monotonic()-start,command=list(map(str,command))))
  (out/'summary.json').write_text(json.dumps(dict(status='RUNNING'if r.returncode==0 else'FAIL',stages=rows),indent=2)+'\n');print(name,rows[-1]['status'],flush=True)
  if r.returncode:raise SystemExit(1)
 stage('unit',[py,'-m','unittest','discover','-s','tests/unit'])
 stage('patch',[py,'tools/verify_backend_patch.py','--output',out/'patch.json'])
 stage('backend',[py,'tools/test_backend.py','--output',out/'backend'])
 fixture=ROOT/'tests/compiler/os9-aligned-loaded-compare.ll';llc=ROOT/'build/llvm/bin/llc';control=[]
 if a.before_llc:
  r=subprocess.run([str(a.before_llc.resolve()),'-mcpu=mc6809','-O2','-mc6809-os9-split-regalloc','-verify-machineinstrs','-filetype=null',str(fixture)],capture_output=True,text=True,timeout=60,preexec_fn=lambda:resource.setrlimit(resource.RLIMIT_CORE,(0,0)))
  (out/'before-minimal.log').write_text(r.stdout+r.stderr);assert r.returncode and 'ran out of registers during register allocation'in r.stderr,'old backend did not reproduce the failure'
  control.append(dict(id='minimal',exit=r.returncode,verified=True))
 # All pointer predicates compile with the machine verifier; inspect structure,
 # not instruction spelling or an exact assembly snapshot.
 r=subprocess.run([str(llc),'-mcpu=mc6809','-O2','-mc6809-os9-split-regalloc','-verify-machineinstrs','-print-before=regallocbasic','-filter-print-funcs=aligned_loaded_pointer_compare','-filetype=obj',str(fixture),'-o',str(out/'minimal.o')],capture_output=True,text=True,timeout=60)
 (out/'minimal-mir.log').write_text(r.stdout+r.stderr);assert r.returncode==0 and 'CompareBranch_i16_Mem'in r.stderr
 assert not any('CompareBranch_ptr_Mem'in l and l.count(':index16')>1 for l in r.stderr.splitlines())
 for profile in ['nitros9-l1','nitros9-l2']:
  stage('frames-'+profile,[py,'tools/smoke.py','--manifest','tests/os9_aligned_frames.json','--target','os9','--os9-profile',profile,'--results-dir',out/('frames-'+profile),'--jobs',a.jobs])
  stage('abi-'+profile,[py,'tools/smoke.py','--target','os9','--os9-profile',profile,'--case','abi_aligned_pointer','--case','abi_aligned_outgoing','--case','abi_register_pressure','--case','library_arena','--case','library_alloc','--case','library_box','--results-dir',out/('abi-'+profile),'--jobs',a.jobs])
 # DECB keeps its previous arena call policy; confirm the LLVM fix is scoped.
 stage('decb',[py,'tools/smoke.py','--manifest','tests/os9_aligned_frames.json','--target','decb','--storage','hdbdos','--results-dir',out/'decb','--jobs',a.jobs])
 from os9 import PROFILES
 configurations=0;executions=0;inlining=[]
 for profile in ['nitros9-l1','nitros9-l2']:
  result_id=PROFILES[profile]['result_id'];folder=out/('frames-'+profile)/result_id/'abi_os9_inlined_arena/O2';ir=(folder/'regression.ll').read_text()
  assert re.search(r'alloca .*align 16',ir),'missing actual aligned frame'
  assert not re.search(r'\bcall\b[^\n]*(?:allocate|deallocate)',ir),'arena calls not actually inlined'
  inlining.append(dict(profile=profile,verified=True,ir_sha256=hashlib.sha256(ir.encode()).hexdigest()))
  if a.before_llc and profile=='nitros9-l1':
   r=subprocess.run([str(a.before_llc.resolve()),'-mcpu=mc6809','-O2','-mc6809-os9-split-regalloc','-verify-machineinstrs','-filetype=null',str(folder/'regression.ll')],capture_output=True,text=True,timeout=60,preexec_fn=lambda:resource.setrlimit(resource.RLIMIT_CORE,(0,0)))
   (out/'before-inlined-arena.log').write_text(r.stdout+r.stderr);assert r.returncode and 'ran out of registers during register allocation'in r.stderr;control.append(dict(id='inlined-arena',exit=r.returncode,verified=True))
 cache={}
 def sha(p):
  p=Path(p)
  if p not in cache:cache[p]=hashlib.sha256(p.read_bytes()).hexdigest()
  return cache[p]
 for name in ['frames-nitros9-l1','frames-nitros9-l2','abi-nitros9-l1','abi-nitros9-l2','decb']:
  for summary in (out/name).glob('*-summary.json'):
   for row in json.loads(summary.read_text()):
    assert row['status']=='PASS'and row['host']=='PASS'
    assert sha(ROOT/'build/llvm/lib/libLLVM.so.24.0git')==row['compiler_llvm_sha256']
    for source,digest in row['dependency_sha256'].items():assert sha(ROOT/source)==digest,'stale '+source
    assert row['vectors']and all(v['verified']and v['status']=='PASS'for v in row['vectors'])
    configurations+=1;executions+=len(row['vectors'])
 result=dict(status='PASS',scope='Aligned-frame comparisons and inlined real arena; O0/O2, NitrOS-9 I/II plus HDB-DOS regression',configurations=configurations,verified_target_executions=executions,inlining=inlining,before_control=control if control else'NOT_REQUESTED',stages=rows,llvm_sha256=sha(ROOT/'build/llvm/lib/libLLVM.so.24.0git'),patch_sha256=sha(ROOT/'patches/llvm-mc6809-rust.patch'))
 (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
