#!/usr/bin/env python3
"""Exercise Orbital joystick ports, deadzone, shield, priority and PIA restore."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from bench_measure import delta_cycles,monitor,ticks
from coco import CoCo
from ebdt_disk import disk_image,read_files
from orbital_artifact import disk_path
from smoke import symbols
from std_disk_gate import prepare,release
from test_orbital_patrol import framebuffer_palette, Session,TITLE,WAVE,front,game_start,key,logical_pixel
from test_orbital_shield import shield_pixels

ROOT=Path(__file__).resolve().parents[1]

def command(remote,words):
    assert monitor(remote,'input '+words)==''

def axis(remote,port,x,y):
    command(remote,f'axis {port} 0 {x}');command(remote,f'axis {port} 1 {y}')

def pins(remote):
    controls=bytes(remote.read(address,1)[0]&63 for address in (0xff01,0xff03,0xff21,0xff23))
    values=[]
    for control,data in [(0xff03,0xff02),(0xff21,0xff20)]:
        saved=remote.read(control,1)[0]&63
        remote.write(control,bytes([saved|4]));values.append(remote.read(data,1)[0])
        remote.write(control,bytes([saved&~4]));values.append(remote.read(data,1)[0])
        remote.write(control,bytes([saved]))
    return controls+bytes(values)

def kernels(remote,labels,port,armed,other_bits=0):
    original=remote.registers();stack=0x44e0;sentinel=0x4c70
    saved_stack=remote.read(stack-64,64);cases=[]
    try:
        values=[0,16384,25087,25088,25089,32768,41471,41472,41473,65535]
        for x in values:
            for y in values:
                axis(remote,port,x,y)
                before=pins(remote)
                remote.write(stack-2,sentinel.to_bytes(2,'big'))
                for name,value in [('s',stack-2),('pc',labels['orbital_joystick_axes']),('y',0x1234),('u',0x5678)]:remote.set_register(name,value)
                start=ticks(remote);remote.until(sentinel);cycles=delta_cycles(start,ticks(remote));after=remote.registers()
                # XRoar models a DAC threshold at the center of each 6-bit bin.
                expected=((int(x<25088)|int(x>=41472)*2|int(y>=41472)*4)|other_bits)if armed else 0
                assert after['b']==expected,(port,armed,x,y,after['b'],expected)
                assert after['s']==stack and after['y']==0x1234 and after['u']==0x5678 and after['dp']==original['dp']
                assert after['cc']&0x50==original['cc']&0x50 and pins(remote)==before,'PIA or IRQ state changed'
                cases.append(dict(x=x,y=y,bits=expected,cycles=cycles))
    finally:
        remote.write(stack-64,saved_stack)
        for name in ['s','x','y','u','a','b','dp','cc','pc']:remote.set_register(name,original[name])
    return cases

def opening(build,out,port,width):
    files=read_files(disk_path(build).read_bytes());files['TEST.BAS']['data']=b'10 RUN "ORBIT"\r'
    disk=out/f'opening-{port}.dsk'
    disk.write_bytes(prepare(disk_image([(name,item['type'],item['ascii'],item['data'])for name,item in files.items()])))
    intro=symbols(build/'intro.map');labels=symbols(build/'game/program.map')
    with CoCo(disk,out/f'opening-{port}.log',pseudo_regs=True)as machine:
        remote=machine.remote;remote.sock.settimeout(60)
        command(remote,'buttons 0')
        for p in [0,1]:axis(remote,p,32768,32768)
        release(remote)
        for _ in range(2):remote.until(intro['orbital_opening_field'])
        command(remote,f'buttons {1<<port}');game_start(remote,labels)
        game=Session(remote,labels,width);assert game.presented()[0]==TITLE
        for _ in range(3):assert game.step()[0]==TITLE,'held cover fire skipped the title'
        command(remote,'buttons 0');assert game.step()[0]==TITLE
        command(remote,f'buttons {1<<port}');frame=game.wait(WAVE)
        command(remote,'buttons 0');frame=game.step()
        assert frame[1]==100 and frame[3]==64-width//2
    return dict(port=port,status='PASS',held_cover_fire_requires_release=True)

def check(build,out):
    manifest = json.loads((build/'manifest.json').read_text())
    mode = manifest['mode']
    pixel_mode = framebuffer_palette(manifest)
    ship_step = manifest.get('ship_step', 1)
    width = manifest.get('ship_size', 16)
    pixels = shield_pixels(width)
    shield_y = 162 - width * 2 - 8
    labels = symbols(build/'game/program.map')
    source=disk_path(build);disk=out/'test.dsk';disk.write_bytes(prepare(source.read_bytes()));records=[]
    for port in [0,1]:
        with CoCo(disk,out/f'port-{port}.log',pseudo_regs=True)as machine:
            remote=machine.remote;remote.sock.settimeout(60)
            command(remote,'buttons 0')
            for p in [0,1]:axis(remote,p,65535,65535)
            release(remote);game_start(remote,labels);game=Session(remote,labels,width)
            frame=game.presented();assert frame[0]==TITLE
            game.step()
            unarmed=kernels(remote,labels,port,False)
            axis(remote,port,32768,32768)
            command(remote,f'buttons {1<<port}')
            frame=game.wait(WAVE);assert frame[1]==100 and frame[3]==64-width//2
            command(remote,'buttons 0');frame=game.step()
            assert frame[3]==64-width//2 and frame[1]==100,'unused port drifted or shielded'
            armed=kernels(remote,labels,port,True)
            axis(remote,port,32768,32768)
            frames=[]
            for name,x,y,buttons,keyboard,steps in [
                ('neutral',32768,32768,0,None,2),
                ('left',0,32768,0,None,4),
                ('right',65535,32768,0,None,4),
                ('down-shield',32768,65535,0,None,4),
                ('release-down',32768,32768,0,None,1),
                ('fire-shield',32768,32768,1<<port,None,4),
                ('release-fire',32768,32768,0,None,1),
                ('keyboard-priority',65535,32768,0,'a',3),
                ('keyboard-cancel',65535,32768,0,'ad',3),
                ('left-fire',0,32768,1<<port,None,3),
                ('right-down',65535,65535,0,None,3),
            ]:
                command(remote,'reset');axis(remote,port,x,y);command(remote,f'buttons {buttons}')
                for character in keyboard or '':key(remote,ord(character))
                for update in range(steps):
                    previous=frame;frame=game.step();assert frame[0]==WAVE,(name,frame.hex())
                    movement=-1 if name in ('left','keyboard-priority','left-fire')else 1 if name in ('right','right-down')else 0
                    shielding=name in ('down-shield','fire-shield','left-fire','right-down')
                    assert frame[3]==previous[3]+movement*ship_step,(name,previous.hex(),frame.hex())
                    activated=shielding and (update==0 and name!='right-down')
                    cost=int(shielding and (activated or frame[20]&3==0))
                    assert frame[1]==previous[1]-cost,(name,previous.hex(),frame.hex())
                    image=remote.read(front(remote),6144);ink=3 if mode=='pmode4'else 2
                    arch=all(logical_pixel(image,(shield_y+dy)*32,frame[3]+dx,pixel_mode)==ink for dx,dy in pixels)
                    assert arch==shielding,(name,frame.hex())
                    frames.append(dict(action=name,x=frame[3],energy=frame[1],page=front(remote)))
            command(remote,'reset');command(remote,'buttons 0')
            both=[]
            if port==1:
                for p in [0,1]:axis(remote,p,32768,32768)
                command(remote,'buttons 3');game.step();command(remote,'buttons 0')
                both+=kernels(remote,labels,0,True)
                # Port 0 finished at full right/down; probe every port-1
                # threshold while both active ports contribute to the result.
                both+=kernels(remote,labels,1,True,other_bits=6)
            records.append(dict(port=port,status='PASS',unarmed_vectors=unarmed,armed_vectors=armed,both_armed_vectors=both,frames=frames))
    openings=[opening(build,out,port,width)for port in [0,1]]
    return dict(status='PASS',mode=mode,records=records,opening=openings,disk_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),map_sha256=hashlib.sha256((build/'game/program.map').read_bytes()).hexdigest())

def main():
    parser=argparse.ArgumentParser(__doc__);parser.add_argument('--build',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
    report=check(args.build.resolve(),out);(out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['mode'],'both ports: fire start, analog movement, Down/fire shield, keyboard priority and native PIA restoration PASS')

if __name__=='__main__':main()
