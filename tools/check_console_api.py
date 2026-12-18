#!/usr/bin/env python3
"""Check that ownership errors are rejected by the actual target Rust compiler."""
import argparse
import json
from pathlib import Path
import subprocess
from smoke import ROOT


def check(artifacts,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=True);rows=[]
    for source,target,library,diagnostic in [
        ('mapped_framebuffer_escape','os9',Path(artifacts)/'os9-core/nitros9-l2/console_terminal/O2','lifetime may not live long enough'),
        ('competing_firmware_reader','decb',Path(artifacts)/'decb/decb/console_terminal/O2','E0499'),
    ]:
        command=[ROOT/'build/rust/host/stage1/bin/rustc','-Zunstable-options','--edition=2024','--crate-type=rlib','--emit=metadata',
                 '--target',ROOT/'targets'/('mc6809-unknown-'+target+'.json'),'--sysroot',ROOT/'build/sysroot','-Cpanic=abort',
                 '--extern=coco_runtime='+str(library/'libcoco_runtime.rlib'),'--extern=coco_console='+str(library/'libcoco_console.rlib'),'--extern=coco_video='+str(library/'libcoco_video.rlib'),'-Ldependency='+str(library),
                 ROOT/'tests/console_api'/(source+'.rs'),'-o',output/(source+'.rmeta')]
        run=subprocess.run(list(map(str,command)),capture_output=True,text=True)
        (output/(source+'.log')).write_text(run.stdout+run.stderr)
        rows.append(dict(source=source,target=target,rejected=run.returncode!=0 and diagnostic in run.stderr,diagnostic=diagnostic))
    (output/'result.json').write_text(json.dumps(rows,indent=2)+'\n')
    return all(row['rejected']for row in rows)


if __name__=='__main__':
    p=argparse.ArgumentParser(__doc__);p.add_argument('--artifacts',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();raise SystemExit(0 if check(a.artifacts,a.output)else 1)
