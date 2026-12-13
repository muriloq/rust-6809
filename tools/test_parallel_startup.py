#!/usr/bin/env python3
"""Execution regression for contended XRoar debugger startup; keep transport checks."""
import argparse,concurrent.futures,hashlib,json,shutil
from pathlib import Path
from smoke import ROOT,execute


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--source-results',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--jobs',type=int,default=8);p.add_argument('--per-opt',type=int,default=64)
    args=p.parse_args();out=args.output.resolve()
    if out.exists() or args.jobs<1 or args.per_opt<1:p.error('use a fresh output and positive limits')
    out.mkdir(parents=True);sources={}
    for opt in ['0','2']:
        folder=args.source_results/'decb/int_carry'/('O'+opt)
        if json.loads((folder/'result.json').read_text())['status']!='PASS':raise RuntimeError('source case must pass')
        sources[opt]=(folder,json.loads((folder/'vectors.json').read_text())['vectors'])
    def run(item):
        opt,index=item;src,vectors=sources[opt];folder=out/('O'+opt)/f'run-{index:03}';folder.mkdir(parents=True)
        for name in ['test.bin','test.dsk','program.map']:shutil.copyfile(src/name,folder/name)
        value=execute(folder,[vectors[index%len(vectors)]],'decb',folder/'test.dsk')[0]
        log=(folder/'vector-001.xroar.log').read_text()
        row=dict(opt=opt,index=index,vector=value,bind_warning='[gdb] WARNING: bind' in log)
        (folder/'result.json').write_text(json.dumps(row,indent=2)+'\n');return row
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        rows=list(pool.map(run,[(opt,i) for opt in ['0','2'] for i in range(args.per_opt)]))
    status='PASS' if all(r['vector'].get('verified') and not r['bind_warning'] for r in rows) else 'FAIL'
    result=dict(status=status,jobs=args.jobs,verified_executions=sum(bool(r['vector'].get('verified')) for r in rows),
        source_case='int_carry',coco_adapter_sha256=hashlib.sha256((ROOT/'tools/coco.py').read_bytes()).hexdigest(),results=rows)
    (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n');print(status,result['verified_executions'],flush=True)
    return 0 if status=='PASS' else 1


if __name__=='__main__':raise SystemExit(main())
