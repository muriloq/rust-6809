#!/usr/bin/env python3
"""Verify Catch's real video-clock deadline while rendering/audio vary frame cost."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from bench_measure import MASTER_HZ,delta_cycles,monitor,ticks
from coco import CoCo
from smoke import symbols
from std_disk_gate import prepare,release

ROOT=Path(__file__).resolve().parents[1]
CATCH_FIELDS=899

def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('--build',type=Path,required=True);a=p.parse_args();build=a.build.resolve();out=build.parent
    os.environ.setdefault('XROAR',str(ROOT/'.tools/xroar-input/bin/xroar'))
    labels=symbols(build/'program.map');disk=out/'catch-probe.dsk';disk.write_bytes(prepare((build/'test.dsk').read_bytes()))
    with CoCo(disk,out/'catch-xroar.log',pseudo_regs=True)as machine:
        r=machine.remote;r.sock.settimeout(30);release(r);r.until(labels['std_banked_start']);r.until(labels['coco_main']);ret=int.from_bytes(r.read(r.registers()['s'],2),'big')
        r.until(labels['brickstorm_clock']);monitor(r,'input reset');r.write(0x4c80,b'\x08\0\0')
        r.until(labels['brickstorm_frame']);r.until(labels['brickstorm_simulated'])
        initial=r.read(0x4c96,5);assert int.from_bytes(initial[:2],'big')==CATCH_FIELDS and initial[4]==1,'fixture did not collect Catch'
        start=ticks(r);first_field=int.from_bytes(r.read(labels['brickstorm_fields'],2),'big');elapsed=0;samples=[]
        for frame in range(600):
            monitor(r,'input reset');monitor(r,f'input key {120 if frame//3%2==0 else 122} 1')
            r.write(0x4c81,bytes([255 if frame//7%2 else 0]));r.until(labels['brickstorm_frame']);r.until(labels['brickstorm_simulated'])
            raw=r.read(0x4c96,5);remaining=int.from_bytes(raw[:2],'big');fields=int.from_bytes(raw[2:4],'big');attached=raw[4]
            elapsed+=fields;assert remaining==max(0,CATCH_FIELDS-elapsed),('timer is not field based',frame,remaining,elapsed)
            assert bool(attached)==bool(remaining),('Catch did not release at expiry',frame,remaining,attached)
            samples.append(dict(frame=frame,elapsed_fields=fields,remaining_fields=remaining,attached_balls=attached))
            if remaining==0:break
        else:raise AssertionError('Catch failed to expire')
        cycles=delta_cycles(start,ticks(r));last_field=int.from_bytes(r.read(labels['brickstorm_fields'],2),'big');actual_fields=(last_field-first_field)&65535
        assert CATCH_FIELDS-1<=actual_fields<=CATCH_FIELDS+max(s['elapsed_fields']for s in samples)+1,(actual_fields,elapsed)
        monitor(r,'input reset');r.write(0x4c81,b'\0');monitor(r,'input key 81 1');r.until(ret);assert r.registers()['x']==0
    report=dict(integration='PASS',catch_fields=CATCH_FIELDS,ntsc_seconds=CATCH_FIELDS/(MASTER_HZ/16/14934),
                observed_video_fields=actual_fields,observed_cycles=cycles,observed_seconds=cycles/(MASTER_HZ/16),
                frames_until_expiry=len(samples),sampled_frame_fields=sorted({s['elapsed_fields']for s in samples}),
                release_on_expiry='PASS',basic_return='PASS',samples=samples,
                disk_sha256=hashlib.sha256((build/'test.dsk').read_bytes()).hexdigest())
    (out/'catch-verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items()if k!='samples'},indent=2))
if __name__=='__main__':main()
