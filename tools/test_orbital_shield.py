#!/usr/bin/env python3
"""Check released Orbital shield input, drawing, release and native collisions.

The controlled collision fixture uses the linked PM3/PM4 Game layout. It
checks field addresses against live telemetry before modifying guest data;
layout changes require updating this fixture. No guest code is injected.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path

from bench_measure import monitor
from coco import CoCo
from orbital_artifact import disk_path
from pack_orbital_ship import SHIP_LIMIT
from smoke import symbols
from std_disk_gate import prepare,release
from test_orbital_patrol import framebuffer_palette, Session,WAVE,front,game_start,key,logical_pixel

ROOT=Path(__file__).resolve().parents[1]
SPANS=[(5,11),(3,6),(2,4),(1,3),(0,2),(0,1),(0,1),(0,1)]
def shield_pixels(width):
    spans = [(5, width - 5), *SPANS[1:]]
    return {(x, y) for y, (lo, hi) in enumerate(spans)
            for p in range(lo, hi) for x in (p, width-1-p)}


def press_shield(remote,name):
    if name=='S':key(remote,ord('s'))
    else:
        # The monitor injects Unicode, where LF means Enter. '[' produces
        # Down+Shift; pressing/releasing uppercase A then releases Shift and
        # leaves only physical Down. No game update runs during this sequence.
        key(remote,ord('['));key(remote,ord('A'));key(remote,ord('A'),0)
    matrix=bytes.fromhex(monitor(remote,'input matrix').replace(' ',''))
    expected=bytearray([255]*8);expected[3 if name=='S'else 4]&=~(4 if name=='S'else 8)
    assert matrix==expected,(name,matrix.hex(),expected.hex())

def shot_layout(remote, base, frame, manifest):
    energy = int.from_bytes(frame[18:20], 'big')
    current = manifest.get('kaiju_medals', False)
    banking = manifest.get('ship_poses') == 11
    energy_offset = 0xec + int(manifest.get('kaiju', False) and not current)
    assert energy == base + energy_offset, ('Game layout changed', hex(energy - base))
    ship_x = energy + (4 if current else 2 + int(banking))
    assert remote.read(ship_x, 2) == frame[3].to_bytes(2, 'big')
    return energy, ship_x, ship_x + 2, base + (11 if current else 12)


def check(build,out):
    manifest=json.loads((build/'manifest.json').read_text());mode=manifest['mode']
    assert mode in ('pmode3','pmode4')
    pixel_mode = framebuffer_palette(manifest)
    ship_step = manifest.get('ship_step', 1)
    banking = manifest.get('ship_poses') == 11
    width = manifest.get('ship_size', 16)
    ship_y = 162 - width * 2
    pixels = shield_pixels(width)
    stack_guard = SHIP_LIMIT if banking else 0x44f0
    disk=out/'test.dsk';source=disk_path(build);disk.write_bytes(prepare(source.read_bytes()))
    labels=symbols(build/'game/program.map')
    entries=[value for name,value in labels.items()if '4Game15step_enemy_shot'in name]
    assert len(entries)==1
    rows=[]
    with CoCo(disk,out/'xroar.log',pseudo_regs=True)as machine:
        remote=machine.remote;remote.sock.settimeout(60);release(remote)
        game_start(remote,labels);game=Session(remote,labels,width)
        game.presented();game.step();key(remote,32);frame=game.wait(WAVE);monitor(remote,'input reset')
        guard=bytes(range(160,176));remote.write(stack_guard,guard)
        for shield in ['S','Down']:
            for movement in ['still','left','right','opposite']:
                press_shield(remote,shield)
                if movement in ('left','opposite'):key(remote,ord('a'))
                if movement in ('right','opposite'):key(remote,ord('d'))
                for update in range(3):
                    previous=frame;frame=game.step();assert frame[0]==WAVE,frame.hex()
                    drain=int(update==0 or frame[20]&3==0)
                    assert frame[1]==previous[1]-drain,(shield,movement,update,previous.hex(),frame.hex())
                    assert frame[29]&32==int(update==0)*32,(shield,update,frame.hex())
                    direction=-1 if movement=='left'else 1 if movement=='right'else 0
                    assert frame[3]==previous[3]+direction*ship_step
                    image=remote.read(front(remote),6144)
                    expected_ink = 3 if mode == 'pmode4' else 1 if pixel_mode == 'pmode3-blue' else 2
                    assert all(logical_pixel(image,(ship_y-8+y)*32,frame[3]+x, pixel_mode)==expected_ink for x,y in pixels),(shield,movement,frame.hex())
                    assert remote.read(stack_guard,len(guard))==guard
                    rows.append(dict(key=shield,movement=movement,page=front(remote),phase=frame[3]&3,energy=frame[1],ticks=frame[20]))
                monitor(remote,'input reset');frame=game.step()
                image=remote.read(front(remote),6144)
                assert not all(logical_pixel(image,(ship_y-8+y)*32,frame[3]+x, pixel_mode)==expected_ink for x,y in pixels),'shield remained after release'
        # This separately isolates shot interception from keyboard scanning,
        # energy drain, automatic firing, enemy escapes and page rendering.
        remote.until(entries[0]);registers=remote.registers();base=registers['x']
        energy,ship_x,aim_x,shot=shot_layout(remote,base,frame,manifest)
        assert remote.read(base,1)==b'\0'
        saved=remote.read(base,256);scratch=remote.read(0,256)
        ret=int.from_bytes(remote.read(registers['s'],2),'big');collision_cases=0
        for shield in [False,True]:
            for ship in [4,47,48,49,124-width]:
                for dx in [-3,-1,0,1,width//2-1,width-1,width,width+2]:
                    for y in [ship_y+dy for dy in (-25,-16,-15,-12,-11,-10,-9,-8,-7,-1)]:
                        remote.write(base,saved);remote.write(0,scratch)
                        remote.write(base,bytes([shield]));remote.write(energy,b'\x64')
                        remote.write(ship_x,ship.to_bytes(2,'big'));x=ship+dx
                        remote.write(aim_x,x.to_bytes(2,'big',signed=True))
                        remote.write(shot,b'\1'+x.to_bytes(2,'big',signed=True)+y.to_bytes(2,'big',signed=True))
                        for name in ['pc','s','x','y','u','a','b','dp','cc']:remote.set_register(name,registers[name])
                        remote.until(ret);after=remote.registers()
                        inside=0<=dx<width;bottom=y+7
                        blocked=shield and inside and bottom>=ship_y-8
                        damaged=not blocked and inside and bottom>=ship_y
                        assert (remote.read(shot,1)!=b'\0')==(not(blocked or bottom>=ship_y))
                        assert remote.read(energy,1)[0]==(88 if damaged else 100),(shield,ship,dx,y)
                        assert after['s']==registers['s']+2 and after['y']==registers['y'] and after['u']==registers['u'] and after['dp']==registers['dp']
                        collision_cases+=1
        # Send a dot through open space and inspect the live page, then
        # check the old position after that page rotates back to the front.
        remote.write(base,saved);remote.write(0,scratch)
        remote.write(aim_x,b'\0\x08')
        dot_y = ship_y-14
        remote.write(shot,b'\1\0\x08'+(dot_y-6).to_bytes(2, 'big'))
        for name in ['pc','s','x','y','u','a','b','dp','cc']:remote.set_register(name,registers[name])
        assert game.presented()[45]==8
        image=remote.read(front(remote),6144)
        expected={(8,dot_y),(8,dot_y+1)}
        dot={(x,y) for y in range(dot_y-1,dot_y+3) for x in range(7,10)
             if logical_pixel(image,y*32,x, pixel_mode)}
        assert dot==expected,dot
        enemy_ink = 1 if pixel_mode == 'pmode3-blue' else 3
        assert all(logical_pixel(image,y*32,x,pixel_mode)==enemy_ink for x,y in expected)
        game.step();game.step()
        image=remote.read(front(remote),6144)
        assert all(logical_pixel(image,y*32,x, pixel_mode)==0 for x,y in expected)
    return dict(status='PASS',mode=mode,input_frames=rows,collision_cases=collision_cases,disk_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),map_sha256=hashlib.sha256((build/'game/program.map').read_bytes()).hexdigest(),scope='Real S/Down keyboard, four movement combinations, all packed phases, page alternation and release; controlled native shot-method vectors are separate from full updates.')

def main():
    parser=argparse.ArgumentParser(__doc__);parser.add_argument('--build',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
    result=check(args.build.resolve(),out)
    (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['mode'],len(result['input_frames']),'input/render frames,',result['collision_cases'],'native collision vectors PASS')

if __name__=='__main__':main()
