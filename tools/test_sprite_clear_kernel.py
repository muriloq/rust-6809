#!/usr/bin/env python3
"""Check every fill width, zero heights, framebuffer bounds and native ABI."""
import argparse,json,os
from pathlib import Path
from orbital_artifact import disk_path
from coco import CoCo
from smoke import symbols
from bench_measure import ticks,delta_cycles
from std_disk_gate import prepare,release
from test_orbital_patrol import Session
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True);build=a.build.resolve();disk=out/'probe.dsk';disk.write_bytes(prepare(disk_path(build).read_bytes()));labels=symbols(build/'game/program.map');os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');rows=[]
 with CoCo(disk,out/'xroar.log','decb',pseudo_regs=True)as m:
  r=m.remote;r.sock.settimeout(90);release(r);r.until(labels['_start']);Session(r,labels,16).presented();original=r.registers();stack=0x4ce0;packet=0x4c80;sentinel=0x4c60
  for width in range(33):
   for height in (0,1,5):
    for fill in (0,85,255):
     x=min(3,32-width);start=0xe00+10*32+x;before=bytes([0xa5])*6144;want=bytearray(before)
     for y in range(height):want[10*32+x+y*32:10*32+x+y*32+width]=bytes([fill])*width
     for at in range(0,6144,256):r.write(0xe00+at,before[at:at+256])
     r.write(0xdf0,b'\x5a'*16);r.write(0x2600,b'\x5a'*16);r.write(packet,start.to_bytes(2,'big')+bytes([width,height,fill]));r.write(stack-2,sentinel.to_bytes(2,'big'));r.write(stack-48,b'\x6b'*16)
     for reg,val in [('s',stack-2),('x',packet),('y',0x1234),('u',0x5678),('pc',labels['sprite_clear_rect_stack'])]:r.set_register(reg,val)
     begin=ticks(r);r.until(sentinel);elapsed=delta_cycles(begin,ticks(r));after=r.registers()
     assert r.read(0xe00,6144)==want,(width,height,fill,'pixels')
     assert r.read(0xdf0,16)==b'\x5a'*16 and r.read(0x2600,16)==b'\x5a'*16,'framebuffer guards'
     assert r.read(stack-48,16)==b'\x6b'*16,'stack guard'
     assert after['s']==stack and after['x']==packet and after['y']==0x1234 and after['u']==0x5678 and after['dp']==original['dp'] and (after['cc']&0x50)==(original['cc']&0x50),'ABI'
     rows.append(dict(width=width,height=height,fill=fill,cycles=elapsed))
 result=dict(status='PASS',cases=len(rows),IRQ_enabled=not bool(original['cc']&16),samples=rows);(out/'summary.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS',len(rows),'clear vectors',flush=True)
if __name__=='__main__':main()
