#!/usr/bin/env python3
"""Exercise the native four-entry SG remap with canonical and arbitrary bytes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from bench_measure import delta_cycles,ticks
from coco import CoCo
from smoke import symbols

ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--build',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();build=args.build.resolve();out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    labels=symbols(build/'sg24/program.map')
    os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
    cases=[]
    with CoCo(build/'console-viewer.dsk',out/'xroar.log','decb',pseudo_regs=True,input_text='9\r')as machine:
        r=machine.remote;r.sock.settimeout(90);r.until(labels['coco_viewer_ready']);original=r.registers()
        assert original['sam']&0x1800==0
        for ink in range(8):
            for invert in [False,True]:
                attribute=128|(ink<<4);flip=15 if invert else 0
                def encode(bits):return 128 if bits==0 else attribute|bits
                table=bytes(encode(bits^flip)for bits in [0,5,10,15])
                r.write(0x4c40,table)
                vectors=[(False,source)for source in [b'',bytes([128]),bytes(range(256)),bytes([128,133,138,143])*64]]
                vectors += [(True,source)for source in [b'',bytes([128]),bytes([128,133,138,143])*64]]
                for canonical,source in vectors:
                    # One payload covers every raw byte and both sides of the
                    # fast-path condition. Empty and singleton spans guard tails.
                    r.write(0xdf0,b'\xa5'*16)
                    r.write(0xe00,source)
                    r.write(0xe00+len(source),b'\x5a'*16)
                    packet=b'\x0e\0'+len(source).to_bytes(2,'big')+(b'\x4c\x40'if canonical else bytes([flip,attribute]))
                    r.write(0x4c20,packet);r.write(0x64de,b'\x65\0')
                    kernel='coco_gfx_remap_sg_pairs'if canonical else'coco_gfx_remap_sg'
                    for name,value in [('s',0x64de),('x',0x4c20),('y',0x1234),('u',0x5678),('pc',labels[kernel])]:r.set_register(name,value)
                    start=ticks(r);r.until(0x6500);cycles=delta_cycles(start,ticks(r));after=r.registers()
                    expected=bytes(encode((value&15)^flip)for value in source)
                    assert r.read(0xe00,len(source))==expected,(ink,invert,len(source))
                    assert r.read(0xdf0,16)==b'\xa5'*16 and r.read(0xe00+len(source),16)==b'\x5a'*16
                    assert after['s']==0x64e0 and after['y']==0x1234 and after['u']==0x5678
                    assert after['dp']==original['dp'] and after['cc']&0x50==original['cc']&0x50
                    cases.append(dict(ink=ink,invert=invert,canonical=canonical,bytes=len(source),cycles=cycles))
    report=dict(status='PASS',cases=cases,case_count=len(cases),disk_sha256=hashlib.sha256((build/'console-viewer.dsk').read_bytes()).hexdigest())
    (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print(out/'summary.json')

if __name__=='__main__':main()
