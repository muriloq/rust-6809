#!/usr/bin/env python3
"""Profile unchanged qualified console binaries with the calibrated S observer."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
from bench_measure import monitor
from coco import RunnerError
from profile_std_memory import calibration
from smoke import ROOT,execute,symbols


def profile(artifacts,output):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
    os.environ['XROAR']=str(ROOT/'.tools/xroar-stack/bin/xroar')
    control=calibration(output)
    specs={case['id']:case for case in json.loads((ROOT/'tests/console.json').read_text())}
    rows=[]
    for name,index in [('console_terminal',0),('console_framebuffer',4),('console_hdb_display',4),('console_bitmap_pmode4',0),('console_bitmap_sg24',0)]:
        source=Path(artifacts)/'decb/decb'/name/'O2';folder=output/name;folder.mkdir()
        for file in ['test.dsk','program.map']:shutil.copyfile(source/file,folder/file)
        labels=symbols(folder/'program.map')
        def observer(remote):
            if monitor(remote,'stack version')!='coco-stack-v1':raise RunnerError('wrong stack observer')
            remote.until(labels['rust_entry']);before=remote.registers();top=before['s']+2
            ret=int.from_bytes(remote.read(before['s'],2),'big')
            monitor(remote,f'stack start 0 {top:x} -1 -1 -1')
            remote.until(ret)
            raw=list(map(int,monitor(remote,'stack stop').split()))
            after=remote.registers()
            if len(raw)!=4 or raw[3] or not raw[2] or after['s']!=top or after['dp']!=before['dp']:
                raise RunnerError('stack observation or ABI return failed')
            return dict(caller_sp=top,minimum_sp=raw[0],maximum_sp=raw[1],peak_stack_bytes=top-raw[0],observed_instructions=raw[2])
        vector=specs[name]['vectors'][index]
        result=execute(folder,[vector],kind='decb',observer=observer)[0]
        result.update(id=name,artifact_sha256=hashlib.sha256((folder/'test.dsk').read_bytes()).hexdigest())
        rows.append(result)
    summary=dict(status='PASS'if all(r.get('verified')for r in rows)else'FAIL',
                 scope='rust_entry call/return for the listed release vectors, including nested calls and interrupts; excludes CRT/BASIC outside that interval; not a bound for arbitrary application code',
                 calibration=control,results=rows)
    (output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    return summary


if __name__=='__main__':
    p=argparse.ArgumentParser(__doc__);p.add_argument('--artifacts',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();s=profile(a.artifacts,a.output)
    print(s['status'])
    for r in s['results']:print(r['id'],r.get('resources'))
    raise SystemExit(0 if s['status']=='PASS'else 1)
