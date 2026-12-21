#!/usr/bin/env python3
"""Qualify the allocation-free console with host and actual CoCo executions."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]


def audit_execution(folder):
    rows=[];failures=[]
    for path in sorted(Path(folder).glob('*/*/O*/result.json')):
        data=json.loads(path.read_text());vectors=data.get('vectors',[])
        if data.get('status')!='PASS' or not vectors or not all(v.get('verified')for v in vectors):failures.append(str(path))
        footprints={}
        mapfile=path.parent/'program.map'
        if mapfile.exists():
            for line in mapfile.read_text().splitlines():
                match=re.match(r'\s*([0-9a-f]+)\s+[0-9a-f]+\s+([0-9a-f]+)\s+\d+\s+(\.text|\.rodata|\.data|\.bss)\s*$',line)
                if match:footprints[match[3]]=dict(address=int(match[1],16),bytes=int(match[2],16))
        manifests=[json.loads((ROOT/name).read_text())for name in ['tests/console.json','tests/console_os9.json','tests/console_input.json','tests/console_os9_faults.json']]
        sources={case['id']:ROOT/case.get('source','tests/cases/'+case['id']+'.rs')for manifest in manifests for case in manifest}
        source=sources[data['id']]
        if 'source_sha256'in data and source.exists() and hashlib.sha256(source.read_bytes()).hexdigest()!=data['source_sha256']:failures.append('stale '+str(source))
        for name,digest in data.get('dependency_sha256',{}).items():
            if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:failures.append('stale dependency '+name)
        rows.append(dict(id=data['id'],profile=data['target'],optimization=data['optimization'],status=data['status'],
                         verified_executions=sum(bool(v.get('verified'))for v in vectors),footprint=footprints,result=str(path)))
    if not rows:failures.append('no execution results in '+str(folder))
    return rows,failures


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--host-only',action='store_true')
    parser.add_argument('--jobs',type=int,default=4)
    args=parser.parse_args();out=args.output.resolve()
    if out.exists():parser.error('use a fresh output directory to preserve evidence')
    if args.jobs<1:parser.error('--jobs must be positive')
    out.mkdir(parents=True)
    env=dict(os.environ,CARGO_HOME=str(ROOT/'.tools/cargo'),CARGO_TARGET_DIR=str(out/'host-target'),
             RUSTC=str(ROOT/'.tools/bootstrap/bin/rustc'),RUSTDOC=str(ROOT/'.tools/bootstrap/bin/rustdoc'),RUSTFLAGS='-Aunexpected_cfgs')
    rows=[];stages=[];failures=[]
    def persist():
        summary=dict(status='FAIL'if failures else 'PASS',host_only=args.host_only,stages=stages,failures=failures,
                     configurations=len(rows),verified_target_executions=sum(r['verified_executions']for r in rows),results=rows)
        (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    def run(name,command,extra_env=None,execution=None):
        started=time.monotonic();log=out/(name+'.log');local=dict(env,**(extra_env or {}))
        with log.open('w')as handle:
            handle.write(repr(list(map(str,command)))+'\n');handle.flush()
            result=subprocess.run(list(map(str,command)),cwd=ROOT,env=local,stdout=handle,stderr=subprocess.STDOUT)
        stage=dict(name=name,returncode=result.returncode,wall_seconds=time.monotonic()-started,log=str(log));stages.append(stage)
        if result.returncode:failures.append(name+' failed; see '+str(log))
        if execution:
            records,errors=audit_execution(execution);rows.extend(records);failures.extend(errors)
        persist();print(name,'PASS'if result.returncode==0 and (not execution or not errors)else'FAIL',flush=True)
        return result.returncode==0
    cargo=ROOT/'.tools/bootstrap/bin/cargo'
    run('host',[cargo,'test','--offline','--manifest-path','crates/coco-console/Cargo.toml','--features','fonts','--lib','--test','console'])
    run('host-minimal',[cargo,'test','--offline','--manifest-path','crates/coco-runtime/Cargo.toml','--no-default-features','--lib'])
    run('media-unit',[sys.executable,'-m','unittest','discover','-s','tests/unit','-p','test_console_media.py','-v'])
    if args.host_only:return 1 if failures else 0
    # The input-enabled emulator is required for the physical keyboard protocol.
    target_env={'XROAR':str(ROOT/'.tools/xroar-input/bin/xroar')}
    common=[sys.executable,'tools/smoke.py','--opt','2','--jobs',str(args.jobs)]
    for storage in ['decb','hdbdos']:
        folder=out/storage
        run(storage,[*common,'--manifest','tests/console.json','--group','console','--target','decb','--storage',storage,'--results-dir',folder],target_env,folder)
    profiles=['nitros9-l1','nitros9-l2','tandy-l2','tandy-l2-beta','tandy-windowing']
    profile_flags=[arg for profile in profiles for arg in ['--os9-profile',profile]]
    folder=out/'os9-core'
    run('os9-core',[*common,'--manifest','tests/console.json','--group','console','--target','os9',*profile_flags,'--results-dir',folder],target_env,folder)
    run('ownership-api',[sys.executable,'tools/check_console_api.py','--artifacts',out,'--output',out/'ownership-api'])
    folder=out/'keyboard'
    run('keyboard',[*common,'--manifest','tests/console_input.json','--group','console_input','--target','os9',*profile_flags,'--results-dir',folder],target_env,folder)
    for profile,short in [('nitros9-l1','l1'),('nitros9-l2','l2')]:
        media=out/'media'/short
        if not run('media-'+short,[sys.executable,'tools/console_media.py','--profile',profile,'--output',media]):continue
        folder=out/('display-'+short)
        selection=['--group','console_display']if short=='l1'else['--case','console_os9_display']
        run('display-'+short,[*common,'--manifest','tests/console_os9.json',*selection,'--target','os9','--os9-profile',profile,'--results-dir',folder],
            dict(target_env,OS9_BOOT_DSK=str(media/'boot.dsk')),folder)
    fault_media=out/'media'/'palette-fault-l1'
    if run('media-palette-fault-l1',[sys.executable,'tools/console_media.py','--profile','nitros9-l1',
                                    '--reject-alternate-palette','--output',fault_media]):
        folder=out/'display-palette-fault-l1'
        run('display-palette-fault-l1',[*common,'--manifest','tests/console_os9_faults.json',
                                       '--target','os9','--os9-profile','nitros9-l1','--results-dir',folder],
            dict(target_env,OS9_BOOT_DSK=str(fault_media/'boot.dsk')),folder)
    persist()
    return 1 if failures else 0


if __name__=='__main__':raise SystemExit(main())
