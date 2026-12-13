#!/usr/bin/env python3
"""Check independent C kernel implementations against shared literal vectors."""
import argparse
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'build/benchmark-host')
    args=parser.parse_args()
    if args.output.exists():parser.error('refusing to overwrite host evidence; choose --output')
    args.output.mkdir(parents=True)
    records=[]
    for case in json.loads((ROOT/'tests/cases.json').read_text()):
        if 'kernels' not in case.get('groups',[]):continue
        for level in ['0','2']:
            folder=args.output/case['id']/('O'+level);folder.mkdir(parents=True)
            binary=folder/'host'
            command=[os.environ.get('CC','cc'),'-std=c99','-O'+level,'-Wall','-Wextra',
                     '-fsanitize=undefined','-fno-sanitize-recover=all',str(ROOT/'benchmarks/host.c'),
                     str(ROOT/'benchmarks/cases'/(case['id']+'.c')),'-o',str(binary)]
            (folder/'command.json').write_text(json.dumps(command,indent=2)+'\n')
            with (folder/'compile.log').open('w') as log:
                subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
            for vector in case['vectors']:
                run=subprocess.run([str(binary),*map(str,vector['input'])],capture_output=True,text=True,timeout=5)
                actual=int(run.stdout) if run.returncode==0 and run.stdout.strip().isdigit() else None
                records.append(dict(id=case['id'],optimization=level,**vector,actual=actual,
                                    exit_code=run.returncode,stderr=run.stderr,
                                    status='PASS' if actual==vector['expected'] and not run.returncode else 'FAIL'))
    report=dict(status='PASS' if records and all(r['status']=='PASS' for r in records) else 'FAIL',
                vectors=records,ubsan=True)
    (args.output/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['status'],len(records),'host C vectors at O0/O2 with UBSan')
    return 0 if report['status']=='PASS' else 1


if __name__=='__main__':raise SystemExit(main())
