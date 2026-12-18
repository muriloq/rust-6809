#!/usr/bin/env python3
"""Full supported steps 1-5 smoke suite, with fresh per-vector disks and product checks."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
from os9 import PROFILES
from smoke import ROOT

def audit(folder):
 manifest=json.loads((ROOT/'tests/expanded-services.json').read_text())
 profiles=[('decb','decb')]+[('os9',p['result_id']) for p in PROFILES.values() if p['available']]
 rows=[];failures=[]
 for target,profile in profiles:
  for case in manifest:
   if target not in case['targets']:continue
   opts=case['optimizations'].get(profile,case['optimizations'][target])
   for opt in opts:
    path=folder/'expanded'/profile/case['id']/('O'+opt)/'result.json'
    if not path.exists():failures.append('missing '+str(path));continue
    r=json.loads(path.read_text());vectors=r.get('vectors',[])
    if r['status']!='PASS' or len(vectors)!=len(case['vectors']) or not all(v.get('verified') for v in vectors):failures.append('unverified '+str(path))
    source=ROOT/case.get('source','tests/cases/'+case['id']+'.rs')
    if hashlib.sha256(source.read_bytes()).hexdigest()!=r['source_sha256']:failures.append('stale source '+str(path))
    for name,digest in r.get('dependency_sha256',{}).items():
     if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:failures.append('stale '+name)
    rows.append(dict(profile=profile,id=case['id'],optimization=opt,status=r['status'],executions=len(vectors),verified=sum(bool(v.get('verified')) for v in vectors),source_sha256=r['source_sha256'],llvm_sha256=r['compiler_llvm_sha256']))
 result=dict(status='FAIL' if failures else 'PASS',configurations=len(rows),verified_target_executions=sum(r['verified'] for r in rows),failures=failures,results=rows)
 (folder/'expanded-summary.json').write_text(json.dumps(result,indent=2)+'\n');return result

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,default=ROOT/'build/expanded-services');p.add_argument('--jobs',type=int,default=8);args=p.parse_args()
 out=args.output.resolve()
 if out.exists():p.error('use a fresh output directory to preserve evidence')
 out.mkdir(parents=True)
 def run(cmd,log=None):
  with (out/(log or 'commands.log')).open('a') as f:
   f.write(repr(list(map(str,cmd)))+'\n');f.flush();r=subprocess.run(list(map(str,cmd)),cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
  return r.returncode
 rustc=ROOT/'.tools/bootstrap/bin/rustc'
 from smoke import runtime_flags
 links=runtime_flags({},rustc,out,'2',out/'runtime-unit.log')
 if run([rustc,'--edition=2024','--test','--cfg','feature="alloc"',*links,ROOT/'crates/coco-runtime/src/lib.rs','-o',out/'runtime-unit'],'runtime-unit.log') or run([out/'runtime-unit'],'runtime-unit.log'):return 1
 smoke=[sys.executable,ROOT/'tools/smoke.py','--target','all','--parallel-machines','--jobs',args.jobs]
 codes=[run([*smoke,'--manifest',ROOT/'tests/expanded-services.json','--results-dir',out/'expanded'],'expanded.log')]
 expanded=audit(out)
 codes.append(run([*smoke,'--manifest',ROOT/'tests/services.json','--results-dir',out/'services-regression'],'services-regression.log'))
 for target,opts in [('decb',['2']),('os9',['0','2'])]:
  for opt in opts:
   cmd=[sys.executable,ROOT/'tools/cargo_coco.py','--manifest-path',ROOT/'examples/standard/Cargo.toml','--target',target,'--output',out/'products'/(target+'-O'+opt)]
   if opt=='2':cmd+=['--release']
   codes.append(run(cmd))
 if not any(codes):codes.append(run([sys.executable,ROOT/'tools/test_standard_products.py','--packages',out/'products','--output',out/'product-execution'],'products.log'))
 for target in ['decb','rom','os9']:
  codes.append(run([sys.executable,ROOT/'tools/smoke.py','--case','library_arena','--case','library_alloc','--case','library_box','--target',target,'--jobs',args.jobs,'--parallel-machines','--results-dir',out/'allocation-regression'], 'allocation-regression.log'))
 summary=dict(status='PASS' if not any(codes) and expanded['status']=='PASS' else 'FAIL',expanded=expanded,command_exit_codes=codes)
 (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
 print(summary['status'],str(out/'summary.json'));return 0 if summary['status']=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
