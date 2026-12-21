#!/usr/bin/env python3
"""Independent pixel oracle, displayed-page write guard, retries and cycle measurement in XRoar."""
import argparse,json,os,re
from functools import lru_cache
from pathlib import Path
from coco import CoCo
from smoke import symbols
from sprite_native_probe import verify
from bench_measure import monitor,ticks,delta_cycles
from std_disk_gate import prepare,release
ROOT=Path(__file__).resolve().parents[1]
MODES=['pmode3','pmode4','sg24']
GEOMETRY={'pmode3':(128,4,2),'pmode4':(256,8,1),'sg24':(64,2,4)}

def actors(packet):
 count=packet[20] or 3
 assert count in (3,5)
 offsets=(9,12,15,32,35)
 return [tuple(packet[offset:offset+3]) for offset in offsets[:count]]

@lru_cache(maxsize=None)
def assets(mode,count):
 folder=ROOT/'examples/sprites/generated'
 if count==5:folder=folder/'invaders'
 frames=json.loads((folder/'frames.json').read_text())['frames']
 return [(entry['size'][0],(folder/(entry['name']+'.'+mode)).read_bytes()) for entry in frames]

def check_motion(mode,packet,frame,scene):
 width,unit,repeat=GEOMETRY[mode]
 step=frame%48
 assert int.from_bytes(packet[7:9],'big')==step
 if scene=='invaders':
  origins=[(0,16),(width//3,16),(width-20,16),(width//6,104),(width*2//3,104)]
  sequences=[(i*4,4,ticks) for i,ticks in enumerate((4,3,2,4,3))]
 else:
  origins=[(4,24),(width-20,12),(width-20,116)]
  sequences=[(0,3,4),(3,4,3),(7,4,2)]
 dx=min(step%16,16-step%16)//2
 dy=min(step%8,8-step%8)
 expected=[(x+dx,y+dy,first+(step//ticks)%count)
           for (x,y),(first,count,ticks) in zip(origins,sequences,strict=True)]
 assert actors(packet)==expected,(mode,frame,actors(packet),expected)
 # Even the packed bytes at each sprite edge must stay inside its own lane.
 current=assets(mode,len(expected))
 boxes=[]
 for x,y,pose in expected:
  size=current[pose][0]
  box=(x//unit,y,(x+size+unit-1)//unit,y+size*repeat)
  assert box[2]<=32 and box[3]<=192
  for left,top,right,bottom in boxes:
   assert box[2]<=left or right<=box[0] or box[3]<=top or bottom<=box[1]
  boxes.append(box)

def oracle(mode,packet):
 out=bytearray([0x80 if mode=='sg24'else 0])*6144
 sprites=actors(packet);frames=assets(mode,len(sprites));width,unit,repeat=GEOMETRY[mode]
 for x,y,f in sprites:
  size,data=frames[f]
  for sy in range(size*repeat):
   for sx in range(size):
    b=data[(sy//repeat)*(size//unit)+sx//unit]
    if mode=='sg24':c=(8|((b>>4)&7))if b&(10 if sx%2==0 else 5)else 0
    else:c=(b>>((unit-1-sx%unit)*(8//unit)))&((1<<(8//unit))-1)
    dx,dy=x+sx,y+sy
    if not c or dx>=width or dy>=192:continue
    off=dy*32+dx//unit
    if mode=='sg24':out[off]=0x80|((c&7)<<4)|(out[off]&15)|(10 if dx%2==0 else 5)
    else:
     shift=(unit-1-dx%unit)*(8//unit);mask=((1<<(8//unit))-1)<<shift;out[off]=(out[off]&~mask)|(c<<shift)
 out[0]=255 if packet[19] else out[0];out[1]=255 if packet[18] else out[1]
 return out
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',type=Path,default=ROOT/'build/sprites-demo');p.add_argument('--output',type=Path,default=ROOT/'build/sprites-validation');a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
 os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');disk=a.output/'test.dsk';disk.write_bytes(prepare((a.build/'sprites-demo.dsk').read_bytes()));reports=[]
 manifest=json.loads((a.build/'manifest.json').read_text())
 with CoCo(disk,a.output/'xroar.log','decb',pseudo_regs=True,input_text='1\r')as machine:
  r=machine.remote;r.sock.settimeout(30);print('attached',flush=True);release(r);print('released',flush=True)
  for case in manifest['modes']:
   mode=case['mode'];scene=case.get('scene',manifest['scene']);directory=case.get('directory',mode)
   labels=symbols(a.build/directory/'program.map');print('loading',scene,mode,flush=True);r.until(labels['coco_main']);entry=r.registers();ret=int.from_bytes(r.read(entry['s'],2),'big');cycles=[];frame_cycles=[];last_present=None;native=verify(r,labels,mode)if 'coco_gfx_sprite'in labels else[]
   for frame in range(14):
    print(mode,frame,flush=True)
    r.until(labels['sprites_draw_begin']);packet=r.read(0x4c00,38);assert packet[:4]==b'SPRT'and packet[4]==MODES.index(mode)
    check_motion(mode,packet,frame,scene)
    back=int.from_bytes(packet[21:23],'big');front=((r.registers()['sam']>>3)&127)*512;assert {front,back}=={0xe00,0x2600}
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
     (a.output/(scene+'-'+mode+'-frame0.bin')).write_bytes(actual)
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
   reports.append(dict(scene=scene,mode=mode,entry_sp=entry['s'],native_packets=native,frames=14,draw_cycles=cycles,frame_cycles=frame_cycles,timeout_retry=True,fs_edge_to_first_sam_write_cycles=latency))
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
