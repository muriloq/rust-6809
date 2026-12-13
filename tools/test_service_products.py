#!/usr/bin/env python3
"""Execute unchanged services example packages; verify screen/file bytes and exit."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
from smoke import ROOT,StageFailure
from test_product_entries import screen_product,os9_product

def negative_control(folder,source):
    """Break the emitted character mask in a private ROM; never edit production."""
    package=folder/'package';package.mkdir(parents=True)
    output=folder/'execution';output.mkdir()
    shutil.copyfile(source/'program.map',package/'program.map')
    raw=bytearray((source/'test.rom').read_bytes())
    symbols=[line.split() for line in (source/'program.map').read_text().splitlines()
             if line.endswith('<coco_runtime::io::Console as coco_runtime::io::Write>::write')]
    if len(symbols)!=1:raise RuntimeError('console writer symbol is not unique')
    start=int(symbols[0][0],16)-0xc000;size=int(symbols[0][2],16)
    pattern=b'\x84\x3f\xa7' # ANDA #63 immediately before STA
    offsets=[i for i in range(start,start+size-2) if raw[i:i+3]==pattern]
    if len(offsets)!=1:raise RuntimeError('cannot identify unique character-mask instruction')
    offset=offsets[0];raw[offset+1]=0
    (package/'test.rom').write_bytes(raw)
    try:
        screen_product(output,package,'rom',expected=0,
                       screen=bytes(b&63 for b in b'COCO SERVICES 6809'),scan_screen=True)
    except StageFailure as error:
        if error.status!='WRONG_RESULT':raise
        record=dict(status='PASS',observed_status=error.status,address=hex(0xc000+offset),
                    mutation='ANDA #63 changed to ANDA #0',detail=error.detail,
                    original_sha256=hashlib.sha256((source/'test.rom').read_bytes()).hexdigest(),
                    mutant_sha256=hashlib.sha256(raw).hexdigest())
        (folder/'result.json').write_text(json.dumps(record,indent=2)+'\n')
        return record
    raise RuntimeError('broken character-mask instruction escaped the oracle')

def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--packages',type=Path,default=ROOT/'build/services-cargo')
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    folder=args.output.resolve()
    if folder.exists():p.error('use a fresh evidence directory')
    folder.mkdir(parents=True)
    rows=[]
    for target in ['rom','decb','os9']:
        for opt in ['0','2']:
            source=args.packages.resolve()/(target+'-O'+opt)
            out=folder/(target+'-O'+opt);out.mkdir()
            suffix={'rom':'.rom','decb':'.dsk','os9':'.os9'}[target]
            row=dict(target=target,opt=opt,artifact_sha256=hashlib.sha256((source/('test'+suffix)).read_bytes()).hexdigest())
            try:
                if target=='os9':
                    row.update(os9_product(out,source,expected=0,redirect_stdout='/dd/console',
                               files={'console':b'COCO SERVICES 6809\r','rust-log':b'Rust OS-9 file I/O\r'}))
                else:
                    row.update(screen_product(out,source,target,expected=0,
                               screen=bytes(b&63 for b in b'COCO SERVICES 6809'),scan_screen=True))
                row.update(status='PASS',verified=True)
            except Exception as error:
                row.update(status=getattr(error,'status','RUNNER_ERROR'),detail=str(error),verified=False)
            (out/'result.json').write_text(json.dumps(row,indent=2)+'\n')
            rows.append(row);print(target,opt,row['status'],flush=True)
    success=all(row['verified'] for row in rows)
    negative=negative_control(folder/'negative-control',args.packages.resolve()/'rom-O2') if success else None
    (folder/'summary.json').write_text(json.dumps(dict(status='PASS' if success else 'FAIL',results=rows,negative_control=negative),indent=2)+'\n')
    return 0 if success else 1

if __name__=='__main__':raise SystemExit(main())
