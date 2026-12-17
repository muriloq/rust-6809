#!/usr/bin/env python3
"""Execute bounded collection/intrinsic/layout cases on HDB-DOS and NitrOS-9 I/II."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback
import time
from no_std_api_baseline import reaudit
from test_no_std import ROOT, PROFILES, audit_smoke, sha


def collect(out,llvm_library):
    records=[];sources={};vectors=0
    for profile in PROFILES:
        rs,ss,vs,ps=audit_smoke(out/profile,ROOT/'tests/no_std_api_execution.json',None,profile,llvm_library)
        if ps:raise ValueError('unexpected panic')
        records+=rs;sources.update(ss);vectors+=vs
    for spec in json.loads((ROOT/'tests/no_std_api_execution.json').read_text()):
        helper=spec.get('rust_verifier')
        if helper:sources[helper]=sha(ROOT/helper)
    evidence=dict(status='PASS',llvm_sha256=sha(llvm_library),cases=records,source_sha256=sources)
    (out/'execution-evidence.json').write_text(json.dumps(evidence,indent=2)+'\n')
    return evidence,vectors


def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--jobs',type=int,default=4)
    p.add_argument('--llvm-library',type=Path,default=Path(os.environ.get('COCO_LLVM_LIBRARY',ROOT/'build/llvm/lib/libLLVM.so.24.0git')),help='frozen LLVM shared library also selected by LD_LIBRARY_PATH')
    p.add_argument('--baseline',type=Path,help='reaudit an existing full gate instead of rerunning its combination cases')
    p.add_argument('--audit-only',action='store_true',help='reaudit existing complete executions, do not rerun them')
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=a.audit_only);a.llvm_library=a.llvm_library.resolve()
    inputs=[ROOT/'tools/test_no_std_api.py',ROOT/'tools/test_no_std.py',ROOT/'tools/smoke.py',ROOT/'tools/atomic_dependencies.py',ROOT/'tools/core_alloc_inventory.py',ROOT/'tools/std_api_inventory.py',ROOT/'tools/api/std_api_driver.rs',ROOT/'tests/unit/test_api_execution_qualification.py',a.llvm_library,ROOT/'tests/no_std_combinations.json']
    inputs+=list((ROOT/'tools').glob('no_std_api*.py'))+list((ROOT/'tests').glob('no_std_api*.json'))+list((ROOT/'tests/no_std_api').glob('*.rs'))+list((ROOT/'tests/adapters').glob('api_*'))
    inputs += [ROOT/spec['rust_verifier'] for spec in json.loads((ROOT/'tests/no_std_api_execution.json').read_text()) if spec.get('rust_verifier')]
    signature={str(p.relative_to(ROOT)):sha(p)for p in sorted(set(inputs))}
    stamp=str(time.time_ns())
    if (out/'summary.json').exists():
        (out/('previous-summary-'+stamp+'.json')).write_text((out/'summary.json').read_text())
    (out/'summary.json').write_text(json.dumps(dict(status='RUNNING'))+'\n')
    def fresh(name):
        path=out/name
        return out/(name+'-'+stamp) if path.exists() else path
    def stage(name,cmd):
        if (out/(name+'.log')).exists():
            (out/(name+'.log')).rename(out/(name+'-previous-'+stamp+'.log'))
        with (out/(name+'.log')).open('w') as log:
            subprocess.run(list(map(str,cmd)),cwd=ROOT,stdout=log,stderr=log,check=True,timeout=3600)
        print(name,'PASS',flush=True)
    stage('unit',[sys.executable,'-m','unittest','discover','-s','tests/unit'])
    stage('patch',[sys.executable,'tools/verify_backend_patch.py','--output',out/'patch.json'])
    stage('backend',[sys.executable,'tools/test_backend.py','--output',out/'backend'])
    if not a.audit_only:
        for profile in PROFILES:
            cmd=[sys.executable,'tools/smoke.py','--manifest','tests/no_std_api_execution.json','--target','decb' if profile=='hdbdos' else 'os9',
                 '--results-dir',out/profile,'--jobs',a.jobs,'--overflow-checks','on','--llvm-library',a.llvm_library]
            cmd+=['--storage','hdbdos'] if profile=='hdbdos' else ['--os9-profile',profile]
            stage(profile,cmd)
    evidence,vectors=collect(out,a.llvm_library)
    new_configurations=len(evidence['cases'])
    baseline=None
    if a.baseline:
        baseline,records,sources=reaudit(a.baseline.resolve())
        evidence['cases']+=records;evidence['source_sha256'].update(sources)
        (out/'baseline-audit.json').write_text(json.dumps(baseline,indent=2)+'\n')
    else:
        for profile in PROFILES:
            folder=out/('combinations-'+profile)
            if not a.audit_only:
                cmd=[sys.executable,'tools/smoke.py','--manifest','tests/no_std_combinations.json','--target','decb' if profile=='hdbdos' else 'os9',
                     '--results-dir',folder,'--jobs',a.jobs,'--overflow-checks','on','--llvm-library',a.llvm_library]
                cmd+=['--storage','hdbdos'] if profile=='hdbdos' else ['--os9-profile',profile]
                stage('combinations-'+profile,cmd)
            rs,ss,_,_=audit_smoke(folder,ROOT/'tests/no_std_combinations.json',None,profile,a.llvm_library)
            evidence['cases']+=rs;evidence['source_sha256'].update(ss)
    (out/'execution-evidence.json').write_text(json.dumps(evidence,indent=2)+'\n')
    mutation=fresh('mutation');inventory=fresh('api-inventory')
    stage('mutation',[sys.executable,'tools/mutate_no_std_api.py','--output',mutation])
    stage('inventory',[sys.executable,'tools/core_alloc_inventory.py','--evidence',out/'execution-evidence.json','--output',inventory])
    if any(sha(ROOT/n)!=h for n,h in signature.items()):raise ValueError('qualification inputs changed during campaign')
    (out/'summary.json').write_text(json.dumps(dict(status='PASS',input_sha256=signature,new_configurations=new_configurations,verified_new_target_executions=vectors,mapped_configurations=len(evidence['cases']),baseline=baseline,inventory=str(inventory),mutation=str(mutation),source_sha256=evidence['source_sha256']),indent=2)+'\n')
    print('PASS',new_configurations,'new configurations /',vectors,'new target executions;',len(evidence['cases'])-new_configurations,'supporting combination configurations',flush=True)

if __name__=='__main__':
    try:main()
    except Exception:
        # Preserve failing artifacts and a non-PASS campaign state.
        if '--output' in sys.argv:
            folder=Path(sys.argv[sys.argv.index('--output')+1])
            if folder.is_dir():(folder/'summary.json').write_text(json.dumps(dict(status='FAIL',detail=traceback.format_exc()),indent=2)+'\n')
        raise
