#!/usr/bin/env python3
"""Host unit tests and shared O0/O2 XRoar services regressions on all profiles."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

def summarize(folder):
    from os9 import PROFILES
    cases = json.loads((ROOT/'tests/services.json').read_text())
    profiles = ['decb','rom']+[config['result_id'] for config in PROFILES.values() if config['available']]
    rows, failures = [], []
    for profile in profiles:
        for case in cases:
            for opt in ['0','2']:
                path = folder/'execution'/profile/case['id']/('O'+opt)/'result.json'
                if not path.exists():
                    failures.append('missing '+str(path));continue
                result = json.loads(path.read_text())
                vectors = result.get('vectors',[])
                if result['status'] != 'PASS' or len(vectors) != len(case['vectors']) or not all(v.get('verified') for v in vectors):
                    failures.append('unverified '+str(path))
                source = ROOT/case.get('source','tests/cases/'+case['id']+'.rs')
                if hashlib.sha256(source.read_bytes()).hexdigest() != result['source_sha256']:
                    failures.append('stale source '+str(path))
                for name,digest in result.get('dependency_sha256',{}).items():
                    if hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != digest:
                        failures.append('stale dependency '+name)
                rows.append(dict(profile=profile,id=case['id'],optimization=opt,status=result['status'],
                                 executions=len(vectors),source_sha256=result['source_sha256'],
                                 llvm_sha256=result['compiler_llvm_sha256']))
    summary=dict(status='FAIL' if failures else 'PASS',configurations=len(rows),
                 verified_target_executions=sum(row['executions'] for row in rows if row['status']=='PASS'),
                 profiles=profiles,failures=failures,results=rows)
    (folder/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    return summary

def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--output', type=Path, default=ROOT/'build/services')
    p.add_argument('--jobs', type=int, default=8)
    args = p.parse_args()
    folder = args.output.resolve()
    if folder.exists():
        p.error('use a new output directory to retain previous evidence')
    folder.mkdir(parents=True)
    rustc = ROOT/'.tools/bootstrap/bin/rustc'
    from smoke import runtime_flags
    links=runtime_flags({},rustc,folder,'2',folder/'host-unit.log')
    with (folder/'host-unit.log').open('a') as log:
        for cmd in [[str(rustc), '--edition=2024', '--test', *links, str(ROOT/'crates/coco-runtime/src/lib.rs'), '-o', str(folder/'runtime-unit')], [str(folder/'runtime-unit')]]:
            subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)
    code = subprocess.call([sys.executable, str(ROOT/'tools/smoke.py'), '--manifest', str(ROOT/'tests/services.json'),
                            '--target', 'all', '--parallel-machines', '--jobs', str(args.jobs),
                            '--results-dir', str(folder/'execution')], cwd=ROOT)
    summary = summarize(folder)
    return code or (0 if summary['status']=='PASS' else 1)

if __name__ == '__main__':
    raise SystemExit(main())
