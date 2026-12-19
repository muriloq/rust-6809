#!/usr/bin/env python3
"""Execute packaged BASIC console viewers, pan with real keys, then quit."""
import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path
from bench_measure import monitor
from coco import CoCo,RunnerError
from smoke import ROOT,symbols


def verify_bitmap_text(memory,columns):
    cw=8 if columns==32 else 5 if columns==51 else 6
    expected={
        'a':[0,0,0x70,8,0x78,0x88,0x78,0],
        'A':[0x70,0x88,0x88,0xf8,0x88,0x88,0x88,0],
        'ú':[0x10,0x20,0x88,0x88,0x88,0x98,0x68,0],
        'ã':[0x50,0xa0,0x70,8,0x78,0x88,0x78,0],
        'ç':[0,0,0x70,0x80,0x88,0x70,0x20,0x40],
        'é':[0x10,0x20,0x70,0x88,0xf8,0x80,0x70,0],
        'Á':[0x10,0x20,0x70,0x88,0xf8,0x88,0x88,0],
        'É':[0x10,0x20,0xf8,0x80,0xf0,0x80,0xf8,0],
        'Í':[0x10,0x20,0x70,0x20,0x20,0x20,0x70,0],
        'Ó':[0x10,0x20,0x70,0x88,0x88,0x88,0x70,0],
        'Ú':[0x10,0x20,0x88,0x88,0x88,0x88,0x70,0],
        'õ':[0x50,0xa0,0x70,0x88,0x88,0x88,0x70,0],
        'à':[0x40,0x20,0x70,8,0x78,0x88,0x78,0],
        'â':[0x20,0x50,0x70,8,0x78,0x88,0x78,0],
        'ê':[0x20,0x50,0x70,0x88,0xf8,0x80,0x70,0],
        'ô':[0x20,0x50,0x70,0x88,0x88,0x88,0x70,0],
        'ü':[0x50,0,0x88,0x88,0x88,0x98,0x68,0],
        'Ç':[0x70,0x88,0x80,0x80,0x88,0x70,0x20,0x40],
    }
    samples=[(9,'Minúsculas: ação, café, português.',False,False),
             (11,'Negrito: ÁÉÍÓÚ ãõç',True,False),(13,'Sublinhado: àâêô ü',False,True),
             (15,'Ambos: ABC abc Çç',True,True)]
    for row,content,bold,underline in samples:
        for column,ch in enumerate(content[:columns]):
            if ch not in expected:continue
            for y,bits in enumerate(expected[ch]):
                if cw==8:bits>>=1
                if bold:bits|=bits>>1
                if underline and y==7:bits=255
                for x in range(cw):
                    px=column*cw+x;actual=bool(memory[(row*8+y)*32+px//8]&(128>>(px%8)))
                    if actual!=bool(bits&(128>>x)):
                        raise RunnerError(f'pt-BR/style pixel differs: {columns} col {column} char {ch} row {row} x{x} y{y}')


def check(package,output,columns,storage=None,bitmap=None,check_text=False):
    package=Path(package).resolve();output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
    os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
    if bitmap is None:bitmap=columns!=32
    labels=symbols(package/'program.map')
    disk=output/'test.dsk';shutil.copyfile(package/'test.dsk',disk)
    media=disk;kind='decb';options={}
    if storage:
        from hdbdos import ide_image
        media=output/'test.img';media.write_bytes(ide_image({0:disk.read_bytes()}));kind='hdbdos';options=dict(firmware_rom=storage['rom'])
    metadata=package/'application.json';all_ram=metadata.exists()and json.loads(metadata.read_text()).get('memory_profile')=='hdbdos-64k'
    with CoCo(media,output/'xroar.log',kind,pseudo_regs=True,**options)as machine:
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
        if all_ram and not r.registers()['sam']&0x8000:raise RunnerError('viewer is not in all-RAM mode')
        mode=r.registers()['sam']&7
        if mode!=(6 if bitmap else 0):raise RunnerError('wrong SAM mode for the actual viewer')
        def prefix():
            return r.read(0x400,1)[0]&63 if not bitmap else r.read(0xe00,1)[0]&(0xff if columns==32 else 0xfc if columns in (40,42) else 0xf8)
        original=12 if not bitmap else 0x40 if columns==32 else 0x80
        panned=47 if not bitmap else 4 if columns==32 else 8
        if prefix()!=original:raise RunnerError('viewer heading did not render L')
        def verify_text():
            if not check_text:return
            if not bitmap:raise RunnerError('bitmap text checks require a bitmap viewer')
            memory=r.read(0xe00,6144)
            verify_bitmap_text(memory,columns)
        verify_text()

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
        address,length=(0xe00,6144)if bitmap else(0x400,512)
        (output/'initial-frame.bin').write_bytes(r.read(address,length))
        key('L',panned)
        (output/'pan-right.bin').write_bytes(r.read(address,length))
        key('H',original);verify_text()
        (output/'pan-left.bin').write_bytes(r.read(address,length))
        monitor(r,'input key 81 1');r.until(ret);returned=r.registers();monitor(r,'input reset')
        if returned['x']!=0 or returned['s']!=entry['s']+2:raise RunnerError('viewer returned an error or changed its stack')
        if r.read(start,end-start)!=program:raise RunnerError('console overwrote its BASIC launcher')
        if r.command('Z2,3e10,1')!='OK':raise RunnerError('return-to-BASIC watchpoint failed')
        if r.command('c')!='S05' or r.read(0x3e10,1)!=b'B':raise RunnerError('BASIC did not resume after EXEC')
        r.command('z2,3e10,1')
    result=dict(status='PASS',columns=columns,verified=True,pan_right=True,pan_left=True,returned_to_basic=True,basic_program_preserved=True,
                bitmap=bitmap,ptbr_styles_verified=check_text,artifact_sha256=hashlib.sha256((package/'test.dsk').read_bytes()).hexdigest())
    (output/'result.json').write_text(json.dumps(result,indent=2)+'\n');return result


if __name__=='__main__':
    p=argparse.ArgumentParser(__doc__);p.add_argument('--package',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--columns',type=int,choices=[32,40,42,51],required=True)
    p.add_argument('--bitmap',action='store_true',default=None,help='PMODE 4, including 32-column bitmap text')
    p.add_argument('--check-text',action='store_true',help='verify pt-BR and styled bitmap pixels before/after panning')
    a=p.parse_args();print(json.dumps(check(a.package,a.output,a.columns,bitmap=a.bitmap,check_text=a.check_text),indent=2))
