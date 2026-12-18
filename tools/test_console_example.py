#!/usr/bin/env python3
"""Execute packaged BASIC console viewers, pan with real keys, then quit."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from bench_measure import monitor
from coco import CoCo,RunnerError
from smoke import ROOT,symbols


def check(package,output,columns):
    package=Path(package).resolve();output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
    os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
    labels=symbols(package/'program.map')
    with CoCo(package/'test.dsk',output/'xroar.log','decb',pseudo_regs=True)as machine:
        r=machine.remote;r.sock.settimeout(60);r.until(labels['coco_main']);entry=r.registers();ret=int.from_bytes(r.read(entry['s'],2),'big')
        start=int.from_bytes(r.read(0x19,2),'big');end=int.from_bytes(r.read(0x1b,2),'big')
        if not 0x3800<=start<end<0x3d00:raise RunnerError('BASIC launcher did not reserve the seven display/canvas pages')
        program=r.read(start,end-start)
        r.until(labels['coco_basic_poll'])
        if monitor(r,'input version')!='coco-input-v1':raise RunnerError('input-enabled emulator required')
        monitor(r,'input reset');monitor(r,'input buttons 0')
        # XRoar's RUN auto-typing bypasses ROM KEYIN, leaving its edge history
        # uninitialized. Let the actual firmware scan neutral keys first, as it
        # would while waiting for a human to press a key. Do not edit guest RAM.
        first=r.registers();first_return=int.from_bytes(r.read(first['s'],2),'big')
        r.until(first_return);r.until(labels['coco_basic_poll'])
        mode=r.registers()['sam']&7
        if mode!=(0 if columns==32 else 6):raise RunnerError('wrong SAM mode for the actual viewer')
        def prefix():
            return r.read(0x400,1)[0]&63 if columns==32 else r.read(0xe00,1)[0]&(0xfc if columns==40 else 0xf8)
        original=12 if columns==32 else 0x80
        panned=47 if columns==32 else 8
        if prefix()!=original:raise RunnerError('viewer heading did not render L')
        def key(character,expected):
            if monitor(r,f'input key {ord(character)} 1'):raise RunnerError('key press failed')
            trace=[]
            for _ in range(128):
                regs=r.registers();poll_return=int.from_bytes(r.read(regs['s'],2),'big')
                r.until(poll_return);value=r.registers()['b']
                r.until(labels['coco_basic_poll'])
                trace.append(dict(byte=value,prefix=prefix(),cc=r.registers()['cc']))
                if prefix()==expected:break
            else:
                (output/'key-trace.json').write_text(json.dumps(dict(character=character,matrix=monitor(r,'input matrix'),pia=r.read(0xff00,4).hex(),key_buffer=r.read(0x152,8).hex(),basic_flags=r.read(0x11a,3).hex(),vector=r.read(0xa000,2).hex(),events=trace),indent=2))
                raise RunnerError('panning key did not update the visible heading')
            monitor(r,'input reset')
        key('L',panned);key('H',original)
        monitor(r,'input key 81 1');r.until(ret);returned=r.registers();monitor(r,'input reset')
        if returned['x']!=0 or returned['s']!=entry['s']+2:raise RunnerError('viewer returned an error or changed its stack')
        if r.read(start,end-start)!=program:raise RunnerError('console overwrote its BASIC launcher')
        if r.command('Z2,3e10,1')!='OK':raise RunnerError('return-to-BASIC watchpoint failed')
        if r.command('c')!='S05' or r.read(0x3e10,1)!=b'B':raise RunnerError('BASIC did not resume after EXEC')
        r.command('z2,3e10,1')
    result=dict(status='PASS',columns=columns,verified=True,pan_right=True,pan_left=True,returned_to_basic=True,basic_program_preserved=True,
                artifact_sha256=hashlib.sha256((package/'test.dsk').read_bytes()).hexdigest())
    (output/'result.json').write_text(json.dumps(result,indent=2)+'\n');return result


if __name__=='__main__':
    p=argparse.ArgumentParser(__doc__);p.add_argument('--package',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--columns',type=int,choices=[32,40,51],required=True)
    a=p.parse_args();print(json.dumps(check(a.package,a.output,a.columns),indent=2))
