#!/usr/bin/env python3
"""Exercise bounded pitch, dirty clusters, rectangle copies and sprite batches."""
import argparse
import json
import os
from pathlib import Path
import random

from bench_measure import delta_cycles, ticks
from benchmark_orbital_blitters import calibrate
from coco import CoCo
from orbital_artifact import disk_path
from smoke import symbols
from std_disk_gate import prepare, release
from test_orbital_patrol import Session, game_start

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--build',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--skip-pitch',action='store_true')
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    manifest=json.loads((a.build/'manifest.json').read_text());sg=manifest['mode'].startswith('sg24');repeat=manifest['sprite_row_repeat']
    labels=symbols(a.build/'game/program.map');disk=a.output/'kernels.dsk';disk.write_bytes(prepare(disk_path(a.build).read_bytes()))
    os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
    report=dict(status='RUNNING',mode=manifest['mode'],groups={})
    with CoCo(disk,a.output/'xroar.log',pseudo_regs=True) as machine:
        r=machine.remote;r.sock.settimeout(90);release(r);game_start(r,labels);Session(r,labels,32 if sg else 16).presented();calibrate(r)
        saved=r.registers();backup=r.read(0xe00,0x3800);counts={};timing={}
        def write(address,data):
            for offset in range(0,len(data),256):r.write(address+offset,data[offset:offset+256])
        def call(name,packet,bound):
            write(0x4400,packet);write(0x4480,b'\xcc'*96);write(0x44de,saved['pc'].to_bytes(2,'big'))
            for reg,v in [('s',0x44de),('x',0x4400),('y',0x1234),('u',0xabcd),('pc',labels[name])]:r.set_register(reg,v)
            start=ticks(r);r.until(saved['pc']);cycles=delta_cycles(start,ticks(r));regs=r.registers()
            assert (regs['y'],regs['u'],regs['s'],regs['dp'])==(0x1234,0xabcd,0x44e0,saved['dp']),name
            assert regs['cc']&0x50==saved['cc']&0x50
            assert r.read(0x4480,96-bound)==b'\xcc'*(96-bound),(name,'stack')
            counts[name]=counts.get(name,0)+1
            lo,hi=timing.get(name,(cycles,cycles));timing[name]=(min(lo,cycles),max(hi,cycles))
            return regs
        try:
            if not a.skip_pitch:
                for length in range(1,256):
                    for progress in range(length+1):
                        regs=call('orbital_pitch',bytes([progress,length]),3)
                        assert regs['b']==min(progress*8//length,7),(progress,length,regs['b'])
                    if length%32==0:print('pitch lengths through',length,'PASS',flush=True)
            source=bytes((i*29+7)&255 for i in range(256));write(0x2600,source)
            for left in range(32):
                for width in range(33-left):
                    for rows in (0,1,7):
                        expected=bytearray(b'\xa5'*256)
                        for row in range(rows):expected[row*32+left:row*32+left+width]=source[row*32+left:row*32+left+width]
                        write(0xe00,b'\xa5'*256)
                        call('orbital_copy_rect',(0xe00+left).to_bytes(2,'big')+(0x2600+left).to_bytes(2,'big')+bytes([width,rows]),8)
                        assert r.read(0xe00,256)==expected,(left,width,rows)
            print('rectangle copy PASS',flush=True)
            rng=random.Random(6809)
            if 'orbital_score_change' in labels:
                pairs=[(n,n)for n in (0,1,999999)]+[(0,1),(123450,123451)]+[(n-1,n)for n in (10,100,1000,10000,100000)]
                pairs += [(rng.randrange(1000000),rng.randrange(1000000))for _ in range(256)]
                for before,after in pairs:
                    text=f'{after:06}'.encode();write(0x4410,text)
                    regs=call('orbital_score_change',b'\x44\x10'+before.to_bytes(3,'big'),32)
                    old=f'{before:06}'.encode();expected=next((i for i in range(6)if old[i]!=text[i]),6)
                    assert regs['b']==expected,(before,after)
                print('score suffix PASS',flush=True)
            for scenario in range(128):
                region=0x4440;write(region-8,b'\xa5'*8+b'\0'*8+b'\xa5'*8);old=[]
                for _ in range(13):
                    left=rng.randrange(32);right=rng.randrange(left+1,33);top=rng.randrange(192);bottom=rng.randrange(top+1,193)
                    bounds=(left,right,top,bottom)
                    actual_overlap=any(l<right and left<rr and t<bottom and top<bb for l,rr,t,bb in old)
                    regs=call('orbital_regions',region.to_bytes(2,'big')+bytes(bounds),6)
                    assert regs['b'] in (0,1) and (not actual_overlap or regs['b']==1)
                    old.append(bounds);data=r.read(region-8,24)
                    assert data[:8]==data[-8:]==b'\xa5'*8
                    clusters=[data[8:12],data[12:16]]
                    assert all(any(c[0]<=b[0] and c[1]>=b[1] and c[2]<=b[2] and c[3]>=b[3] for c in clusters)for b in old)
            print('dirty clusters PASS',flush=True)
            strides=(2,8,16) if sg else (2,4,8)
            for count in range(5):
                for pattern in range(32):
                    expected=bytearray([0x80 if sg else 0]*6144);entries=[]
                    for i in range(count):
                        stride=strides[(pattern+i)%3];rows=1+(pattern+i)%4;xx=4*((pattern+i)%3);yy=3*(i%2);overlap=bool(pattern&(1<<i))
                        raw=bytes((0x80|(4<<4)|(rng.randrange(16)))if sg else rng.choice((0,0xaa,0x80,0x02,0x28,0xa0))for _ in range(stride*rows))
                        address=0x2600+i*64;write(address,raw);entries.append(address.to_bytes(2,'big')+bytes([xx,yy,stride,rows,overlap]))
                        for y in range(rows):
                            for x in range(stride):
                                pixel=raw[y*stride+x]
                                for dy in range(repeat):
                                    at=(yy+y*repeat+dy)*32+xx//4+x
                                    if not overlap:expected[at]=pixel
                                    elif sg:
                                        if pixel!=0x80:expected[at]=(expected[at]&15)|pixel
                                    else:
                                        used=(pixel|(pixel>>1))&0x55;keep=255^(used|(used<<1));expected[at]=(expected[at]&keep)|pixel
                    write(0xe00,bytes([0x80 if sg else 0])*6144)
                    call('orbital_sprites',b'\x0e\0'+bytes([count])+b''.join(entries),32)
                    assert r.read(0xe00,6144)==expected,(count,pattern)
            print('sprite batch PASS',flush=True)
            report['groups']={name:dict(cases=n,min_cycles=timing[name][0],max_cycles=timing[name][1])for name,n in counts.items()}
        finally:
            write(0xe00,backup)
            for name in ('cc','a','b','dp','x','y','u','s','pc'):r.set_register(name,saved[name])
    report['status']='PASS';(a.output/'summary.json').write_text(json.dumps(report,indent=2)+'\n');print(report,flush=True)


if __name__=='__main__':main()
