#!/usr/bin/env python3
"""Replay only proven XRoar GDB bind failures, keeping code, disks and vectors fixed."""
import argparse,hashlib,json,shutil
from pathlib import Path
from smoke import execute


def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('original',type=Path);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();src=args.original.resolve();record=json.loads((src/'result.json').read_text())
    if record['target']!='decb' or record['status']!='RUNNER_ERROR':p.error('expected a DECB runner failure')
    indices=[i for i,v in enumerate(record['vectors']) if not v.get('verified')];logs={}
    for i in indices:
        v=record['vectors'][i];log=src/f'vector-{i+1:03}.xroar.log';text=log.read_text()
        if v['status']!='RUNNER_ERROR' or '[gdb] WARNING: bind 127.0.0.1:' not in text or ' failed' not in text:p.error('failure is not a proven GDB bind collision')
        logs[str(i)]=hashlib.sha256(log.read_bytes()).hexdigest()
    dst=args.output.resolve()/'decb'/record['id']/('O'+record['optimization'])
    if dst.exists():p.error('refusing to overwrite evidence')
    dst.mkdir(parents=True)
    for file in src.iterdir():
        if file.is_file() and file.name!='result.json' and not file.name.startswith('vector-'):shutil.copyfile(file,dst/file.name)
    case=json.loads((src/'vectors.json').read_text());vectors=case.get('target_vectors',case['vectors'])
    replay=execute(dst,[vectors[i] for i in indices],'decb',dst/'test.dsk')
    values=record['vectors'].copy()
    for i,value in zip(indices,replay):values[i]=value
    record.update(vectors=values,status='PASS' if all(v.get('verified') for v in values) else 'FAIL',infrastructure_retry=dict(
        original=str(src),original_result_sha256=hashlib.sha256((src/'result.json').read_bytes()).hexdigest(),
        binary_sha256={n:hashlib.sha256((src/n).read_bytes()).hexdigest() for n in ['test.bin','test.dsk']},
        replayed_original_vector_indices=indices,bind_failure_logs=logs))
    (dst/'result.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],len(replay),'replayed',flush=True)
    return 0 if record['status']=='PASS' else 1


if __name__=='__main__':raise SystemExit(main())
