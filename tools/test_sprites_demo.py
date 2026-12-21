#!/usr/bin/env python3
"""Independent pixel oracle, displayed-page write guard, retries and cycle measurement in XRoar."""
import argparse,json,os,re
from pathlib import Path
from coco import CoCo
from smoke import symbols
from sprite_native_probe import verify
from bench_measure import monitor,ticks,delta_cycles
from std_disk_gate import prepare,release
ROOT=Path(__file__).resolve().parents[1]
MODES=['pmode3','pmode4','sg24']
def oracle(mode,packet):
 out=bytearray([0x80 if mode=='sg24'else 0])*6144
 names=['dragon-'+str(i)for i in range(1,4)]+['spider-'+str(i)for i in range(1,5)]+['wasp-'+str(i)for i in range(1,5)]
 for actor in range(3):
  x,y,f=packet[9+3*actor:12+3*actor];size=32 if f<3 else 16;data=(ROOT/'examples/sprites/generated'/(names[f]+'.'+mode)).read_bytes()
  repeat={"pmode3":2,"pmode4":1,"sg24":4}[mode]
  for sy in range(size*repeat):
   for sx in range(size):
    unit=8 if mode=='pmode4'else 4 if mode=='pmode3'else 2;b=data[(sy//repeat)*(size//unit)+sx//unit]
    if mode=='sg24':c=(8|((b>>4)&7))if b&(10 if sx%2==0 else 5)else 0
    else:c=(b>>((unit-1-sx%unit)*(8//unit)))&((1<<(8//unit))-1)
    dx,dy=x+sx,y+sy
    if not c or dx>=(256 if mode=='pmode4'else 128 if mode=='pmode3'else 64)or dy>=192:continue
    off=dy*32+dx//unit
    if mode=='sg24':out[off]=0x80|((c&7)<<4)|(out[off]&15)|(10 if dx%2==0 else 5)
    else:
     shift=(unit-1-dx%unit)*(8//unit);mask=((1<<(8//unit))-1)<<shift;out[off]=(out[off]&~mask)|(c<<shift)
 out[0]=255 if packet[19] else out[0];out[1]=255 if packet[18] else out[1]
 return out
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',type=Path,default=ROOT/'build/sprites-demo');p.add_argument('--output',type=Path,default=ROOT/'build/sprites-validation');a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
 os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');disk=a.output/'test.dsk';disk.write_bytes(prepare((a.build/'sprites-demo.dsk').read_bytes()));reports=[]
 with CoCo(disk,a.output/'xroar.log','decb',pseudo_regs=True,input_text='1\r')as machine:
  r=machine.remote;r.sock.settimeout(30);print('attached',flush=True);release(r);print('released',flush=True)
  for index,mode in enumerate(MODES):
   labels=symbols(a.build/mode/'program.map');print('loading',mode,flush=True);r.until(labels['coco_main']);entry=r.registers();ret=int.from_bytes(r.read(entry['s'],2),'big');cycles=[];frame_cycles=[];last_present=None;native=verify(r,labels,mode)if 'coco_gfx_sprite'in labels else[]
   for frame in range(14):
    print(mode,frame,flush=True)
    r.until(labels['sprites_draw_begin']);packet=r.read(0x4c00,32);assert packet[:4]==b'SPRT'and packet[4]==index
    back=int.from_bytes(packet[21:23],'big');front=((r.registers()['sam']>>3)&127)*512;assert {front,back}=={0xe00,0x2600}
    repeat={'pmode3':2,'pmode4':1,'sg24':4}[mode]
    boxes=[(packet[9+i*3],packet[10+i*3],32 if i==0 else 16,(32 if i==0 else 16)*repeat)for i in range(3)]
    for i in range(3):
     for j in range(i+1,3):
      x,y,w,h=boxes[i];xx,yy,ww,hh=boxes[j]
      assert x+w+4<=xx or xx+ww+4<=x or y+h+8<=yy or yy+hh+8<=y,'sprites too close'
    if frame==0:assert r.read(front,6144)==bytes([0x80 if mode=='sg24'else 0])*6144,'screen was not cleared'
    visible=r.read(front,6144);expected=oracle(mode,packet);start=ticks(r)
    if frame==0:monitor(r,'trace 1')
    assert r.command(f'Z2,{front:x},1800')=='OK'
    try:r.until(labels['sprites_draw_end'])
    finally:r.command(f'z2,{front:x},1800')
    cycles.append(delta_cycles(start,ticks(r)));
    if frame==0:monitor(r,'trace 0')
    actual=r.read(back,6144)
    if actual!=expected:
     diffs=[(i,a,b)for i,(a,b)in enumerate(zip(actual,expected))if a!=b];raise AssertionError((mode,frame,diffs[:12]))
    if frame==0:
     (a.output/(mode+'-frame0.bin')).write_bytes(actual)
     assert [tuple(packet[9+i*3:11+i*3]) for i in range(3)]==[(4,24),({'pmode3':128,'pmode4':256,'sg24':64}[mode]-20,12),({'pmode3':128,'pmode4':256,'sg24':64}[mode]-20,116)]
    assert r.read(front,6144)==visible
    if frame==3:
     # Suppress the FS status read inside the actual bounded hardware wait,
     # making DoubleBuffer::present return TimedOut, then restore the instruction.
     assert r.command('Z3,ff03,1')=='OK'
     assert r.command('c')=='S05'  # saved PIA control
     assert r.command('c')=='S05'  # first edge-poll read
     poll=r.registers()['pc']-2;instruction=r.read(poll,2)
     assert instruction in (b'\xe6\x84',b'\xa6\x84'),instruction.hex()
     r.write(poll,b'\xc6\0' if instruction[0]==0xe6 else b'\x86\0')
     r.set_register('b' if instruction[0]==0xe6 else 'a',0)
     r.command('z3,ff03,1')
     r.until(labels['sprites_draw_begin']);r.write(poll,instruction);assert r.read(0x4c1f,1)==b'\1';assert ((r.registers()['sam']>>3)&127)*512==front;assert r.read(front,6144)==visible
     r.until(labels['sprites_draw_end']);assert r.read(back,6144)==expected
    if frame==0:
     assert r.command('Z3,ff03,1')=='OK'
     low=False
     for _ in range(4096):
      assert r.command('c')=='S05'
      status=r.read(0xff03,1)[0];low=low or not(status&128)
      if low and status&128:break
     else:raise AssertionError('new FS edge not observed during presentation')
     assert r.registers()['cc']&0x50==0x50
     edge=ticks(r);r.command('z3,ff03,1')
     assert r.command('Z2,ffc6,10')=='OK'
     assert r.command('c')=='S05'
     latency=delta_cycles(edge,ticks(r));assert r.registers()['cc']&0x50==0x50
     r.command('z2,ffc6,10')
    r.until(labels['sprites_present'])
    presented=ticks(r)
    if last_present is not None and frame!=3:frame_cycles.append(delta_cycles(last_present,presented))
    last_present=presented
    if frame==0:assert latency<1500,latency
    assert ((r.registers()['sam']>>3)&127)*512==back
   reports.append(dict(mode=mode,entry_sp=entry['s'],native_packets=native,frames=14,draw_cycles=cycles,frame_cycles=frame_cycles,timeout_retry=True,fs_edge_to_first_sam_write_cycles=latency))
   r.until(labels['coco_basic_poll']);monitor(r,'input reset')
   for _ in range(64):
    monitor(r,'input key 32 1');end=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(end);accepted=r.registers()['b']==32;monitor(r,'input reset')
    if accepted:break
    r.until(labels['coco_basic_poll'])
   else:raise AssertionError('space not accepted')
   r.until(ret);assert r.registers()['x']==0
 minimum=65535;instructions=0
 with (a.output/'xroar.log').open() as log:
  for line in log:
   if m:=re.search(r'\bs=([0-9a-f]{4})\b',line):minimum=min(minimum,int(m[1],16));instructions+=1
 assert instructions>0
 for report in reports:report['draw_stack_minimum_global']=minimum
 (a.output/'summary.json').write_text(json.dumps(dict(status='PASS',checks=reports),indent=2)+'\n');print(a.output/'summary.json')
if __name__=='__main__':main()
