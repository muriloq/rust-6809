#!/usr/bin/env python3
"""Run the native CoCo collision/resistance acceptance entrypoint."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from coco import CoCo
from ebdt_disk import read_files
from smoke import symbols
from std_disk_gate import prepare,release
ROOT=Path(__file__).resolve().parents[1]
def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--build',type=Path,default=ROOT/'build/brickstorm-physics/target')
    parser.add_argument('--timeout',type=float,default=120,help='Debugger timeout for the exhaustive native sprite replay')
    args=parser.parse_args();build=args.build;out=build.parent
    os.environ.setdefault('XROAR',str(ROOT/'.tools/xroar-input/bin/xroar'))
    labels=symbols(build/'program.map');source=(build/'test.dsk').read_bytes()
    disk=out/'probe.dsk';disk.write_bytes(prepare(source))
    with CoCo(disk,out/'xroar.log',pseudo_regs=True) as machine:
        remote=machine.remote;remote.sock.settimeout(args.timeout);release(remote)
        remote.until(labels['std_banked_start']);remote.until(labels['coco_main']);remote.until(labels['brickstorm_physics_check_done'])
        status=int.from_bytes(remote.read(0x4c70,2),'big')
        assert status==0,('native collision acceptance failed',status)
    report=dict(integration='PASS',cases=12,sprite_poses=445,arithmetic='integer only; Q4 contact positions and Q8 velocity',
                coverage=['approaching pair','no repeated bounce','coincident divergence','attached exclusion','full multiball frame','halved resistance minimum one','grazing quantization regression','separation grows for eight frames','445 native paddle poses against scalar sprite oracle','Catch remains active before 15-second field deadline','Catch expires and releases balls at deadline','removed Slow pickup has no effect'],
                disk_sha256=hashlib.sha256(source).hexdigest())
    (out/'physics-verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
