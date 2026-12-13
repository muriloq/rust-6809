#!/usr/bin/env python3
"""Retain infrastructure failures and replay failed vectors with identical OS-9 binaries."""
import argparse, concurrent.futures, hashlib, json, shutil
from pathlib import Path
from os9 import execute_os9


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('original',type=Path)
    parser.add_argument('--output',type=Path,required=True,help='new result root')
    parser.add_argument('--jobs',type=int,default=4)
    parser.add_argument('--completion-module',type=Path,help='add the existing native completion adapter when replaying an older echo-profile timeout')
    args=parser.parse_args()
    if args.jobs<1:parser.error('jobs must be positive')
    src=args.original.resolve();record=json.loads((src/'result.json').read_text())
    allowed={'TIMEOUT'}
    if record['status'] not in allowed or any(not v.get('verified') and v.get('status') not in allowed for v in record.get('vectors',[])):
        parser.error('only recorded timeouts may be retried; other failures require diagnosis')
    profile=record['os9_profile'];case=json.loads((src/'vectors.json').read_text())
    dst=args.output.resolve()/record['target']/record['id']/('O'+record['optimization'])
    if dst.exists():parser.error('refusing to overwrite evidence')
    dst.mkdir(parents=True)
    for p in src.iterdir():
        if p.is_file() and p.name!='result.json':shutil.copyfile(p,dst/p.name)
    binaries={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in src.glob('*.os9')}
    if args.completion_module:
        from os9 import PROFILES
        original_runtime=json.loads((src/'os9-runtime.json').read_text())
        if (src/'finish.os9').exists() or original_runtime['configuration']['completion']!='echo' or PROFILES[profile]['completion']!='native':
            parser.error('completion adapter may only be added to an older echo-profile run; application binaries cannot be replaced')
        shutil.copyfile(src/'os9-runtime.json',dst/'original-os9-runtime.json')
        shutil.copyfile(args.completion_module,dst/'finish.os9')
        record['completion_adapter']=dict(source=str(args.completion_module.resolve()),sha256=hashlib.sha256((dst/'finish.os9').read_bytes()).hexdigest(),reason='use existing close-before-strobe adapter instead of waiting after verified completion')

    original_values=record.get('vectors',[])
    vectors=case.get('target_vectors',case['vectors'])
    # Relocation checks need paired normal/padded executions. Otherwise preserve
    # already verified vectors and replay precisely the failed original inputs.
    full=case.get('os9_relocation',False) or len(original_values)!=len(vectors)
    indices=list(range(len(vectors))) if full else [i for i,v in enumerate(original_values) if not v.get('verified')]
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
        replay=execute_os9(dst,[vectors[i] for i in indices],relocate=case.get('os9_relocation',False),profile=profile,executor=executor)
    if full:values=replay;indices=list(range(len(values)))
    else:
        values=original_values.copy()
        for i,value in zip(indices,replay):values[i]=value
    record.update(vectors=values,status='PASS' if all(v.get('verified') for v in values) else 'FAIL',
                  infrastructure_retry=dict(original=str(src),original_result_sha256=hashlib.sha256((src/'result.json').read_bytes()).hexdigest(),binary_sha256=binaries,replayed_original_vector_indices=indices))
    (dst/'result.json').write_text(json.dumps(record,indent=2)+'\n')
    print(record['status'],len(replay),'replayed;',len(values),'total verified vectors',dst,flush=True)
    return 0 if record['status']=='PASS' else 1


if __name__=='__main__':raise SystemExit(main())
