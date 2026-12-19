#!/usr/bin/env python3
"""Execute real Rust primitives, compare every framebuffer byte, exercise Space/Enter and BASIC return."""
import argparse,hashlib,json,os,shutil
from pathlib import Path
from coco import CoCo
from smoke import symbols
from bench_measure import monitor,ticks,delta_cycles
from std_disk_gate import prepare,release
from build_graphics_random import MODES
ROOT=Path(__file__).resolve().parents[1]
# width,height,packing,SAM,PIA,physical bytes
GEOMETRY=[(128,96,0,3,0xb0,1536),(128,96,1,4,0xc0,3072),(128,192,0,5,0xd0,3072),(128,192,1,6,0xe0,6144),(256,192,0,6,0xf0,6144),(64,32,2,0,0,512),(64,64,3,2,0,2048),(64,96,3,4,0,3072),(64,192,3,6,0,6144)]
def draw(before,mode,packet):
 w,h,kind,_,_,_=GEOMETRY[mode];lw,lh=(w,h)if w*3==h*4 else(256,192);out=bytearray(before);shape=packet[7];x,y,a,b=[int.from_bytes(packet[i:i+2],'big')for i in range(8,16,2)];color=packet[20]
 def pixel(x,y):
  if not(0<=x<w and 0<=y<h):return
  if kind==0:
   off=y*(w//8)+x//8;mask=128>>(x%8);out[off]=(out[off]&~mask)|(mask if color else 0)
  elif kind==1:
   off=y*(w//4)+x//4;shift=6-2*(x%4);out[off]=(out[off]&~(3<<shift))|(color<<shift)
  else:
   off=(y//2 if kind==2 else y)*32+x//2;mask=(8>>((y%2)*2+x%2))if kind==2 else(10 if x%2==0 else 5)
   out[off]=0x80|((color&7)<<4)|(out[off]&15)|mask
 if shape==2:return before
 if shape==0:
  dx=abs(a-x);dy=-abs(b-y);sx=1 if x<a else -1;sy=1 if y<b else -1;e=dx+dy
  while True:
   for py in range(y*h//lh,((y+1)*h+lh-1)//lh):
    for px in range(x*w//lw,((x+1)*w+lw-1)//lw):pixel(px,py)
   if(x,y)==(a,b):break
   twice=2*e
   if twice>=dy:e+=dy;x+=sx
   if twice<=dx:e+=dx;y+=sy
 else:
  left=(x-a)*w//lw;top=(y-a)*h//lh;right=((x+a+1)*w+lw-1)//lw;bottom=((y+a+1)*h+lh-1)//lh
  ew,eh=right-left,bottom-top
  def inside(dx,dy,cw,ch):return cw>0 and ch>0 and dx*dx*ch*ch+dy*dy*cw*cw<=cw*cw*ch*ch
  for py in range(max(0,top),min(h,bottom)):
   for px in range(max(0,left),min(w,right)):
    dx=abs(2*px+1-left-right);dy=abs(2*py+1-top-bottom)
    if inside(dx,dy,ew,eh)and not inside(dx,dy,ew-2,eh-2):pixel(px,py)
 return bytes(out)
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',required=True,type=Path);p.add_argument('--output',required=True,type=Path);p.add_argument('--storage',choices=['decb','hdbdos-floppy'],default='decb');p.add_argument('--publish',action='store_true');args=p.parse_args();build=args.build.resolve();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
 os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');disk=out/'test.dsk';source=build/'graphics-random.dsk';disk.write_bytes(prepare(source.read_bytes()));rom=None
 if args.storage=='hdbdos-floppy':
  from hdbdos import firmware
  rom=firmware(out/'firmware',base=0xff70)
 reports=[];timings=[]
 with CoCo(disk,out/'xroar.log',args.storage,pseudo_regs=True,firmware_rom=rom,input_text="1\r")as machine:
  r=machine.remote;r.sock.settimeout(120);release(r)
  for index,mode in enumerate(MODES):
   labels=symbols(build/mode/'program.map');r.until(labels['coco_main']);entry=r.registers();ret=int.from_bytes(r.read(entry['s'],2),'big');irq=r.read(0x10c,3)
   start=int.from_bytes(r.read(0x19,2),'big');end=int.from_bytes(r.read(0x1b,2),'big');basic=r.read(start,end-start)
   w,h,kind,sam,pia,length=GEOMETRY[index]
   def frame(rotate=False):
    r.until(labels['random_draw_begin']);packet=r.read(0x4c00,28);assert packet[:4]==b'RAND'and packet[4]==index
    front=int.from_bytes(packet[21:23],'big');back=int.from_bytes(packet[23:25],'big')
    assert {front,back}=={0xe00,0x2600} and packet[25]==1
    before=r.read(front,length);before_back=r.read(back,length)
    assert before_back==(bytes((b&0x8f)|((((b>>4)+1)&7)<<4)for b in before)if rotate else before)
    if int.from_bytes(packet[18:20],'big')==0:assert before==bytes([0x80 if kind>=2 else 0])*length,'mode did not clear the complete framebuffer'
    expected=draw(before_back,index,packet)
    assert ((r.registers()['sam']>>3)&127)*512==front
    # Trap any write to the displayed bank while the real primitive is running.
    clock=ticks(r)
    assert r.command(f'Z2,{front:x},{length:x}')=='OK'
    try:r.until(labels['random_draw_end'])
    finally:r.command(f'z2,{front:x},{length:x}')
    timings.append(dict(mode=mode,shape=packet[7],cycles=delta_cycles(clock,ticks(r))))
    (out/'timings.json').write_text(json.dumps(timings,indent=2)+'\n')
    assert r.read(0x4c1c,1)==b'\0'
    actual=r.read(back,length)
    assert r.read(front,length)==before and ((r.registers()['sam']>>3)&127)*512==front
    if actual!=expected:
     (out/f'{mode}-actual.bin').write_bytes(actual);(out/f'{mode}-expected.bin').write_bytes(expected)
     raise AssertionError((mode,packet.hex(),next((i,a,b)for i,(a,b)in enumerate(zip(actual,expected))if a!=b)))
    r.until(labels['random_present'])
    assert ((r.registers()['sam']>>3)&127)*512==back,'completed frame was not page-flipped'
    assert r.read(back,length)==expected
    sync=r.read(0x4c1a,2);assert sync[0]!=sync[1],'swap did not wait for a new VSYNC'
    assert r.registers()['sam']&7==sam
    return packet,actual
   for _ in range(4):packet,image=frame()
   # Release the auto-typed RUN and seed the ROM's real keyboard edge history.
   r.until(labels['coco_basic_poll']);monitor(r,'input reset')
   def key(value):
    for _ in range(64):
     monitor(r,f'input key {value} 1');endpoll=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(endpoll);accepted=r.registers()['b']==value
     monitor(r,'input reset')
     if accepted:return
     r.until(labels['coco_basic_poll'])
    raise AssertionError('keyboard key was never accepted')
   key(13);packet,image=frame(rotate=kind>=2)
   assert packet[5]==1
   assert r.read(0xff22,1)[0]&0xf8==pia|(8 if kind<2 else 0)
   (out/f'{mode}.bin').write_bytes(image)
   r.until(labels['coco_basic_poll']);key(32);r.until(ret);returned=r.registers()
   assert returned['x']==0 and returned['s']==entry['s']+2 and returned['dp']==entry['dp']
   assert r.read(0x10c,3)==irq and r.read(start,len(basic))==basic
   assert r.registers()['sam']&7==0
   reports.append(dict(mode=mode,status='PASS',full_framebuffer_oracle=True,front_buffer_write_watchpoint=True,double_buffer_flip=True,vsync=True,logical_aspect='4:3',native_square_pixels=w*3==h*4,palette=True,space_to_next=True,returned_to_basic=True));print(mode,'PASS',flush=True)
  # Wrap to PMODE 0, then interrupt an in-progress circle with M.
  index=0;mode=MODES[0];labels=symbols(build/mode/'program.map');r.until(labels['coco_main']);entry=r.registers();ret=int.from_bytes(r.read(entry['s'],2),'big')
  r.until(labels['random_draw_begin']);r.until(labels['random_draw_end']);r.until(labels['random_present'])
  r.until(labels['random_draw_begin']);assert r.read(0x4c07,1)==b'\1'
  front=((r.registers()['sam']>>3)&127)*512;visible=r.read(front,GEOMETRY[0][-1])
  # Let a row finish before pressing M at the next cooperative checkpoint.
  r.until(labels['coco_basic_poll']);endpoll=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(endpoll);r.until(labels['coco_basic_poll'])
  clock=ticks(r);key(ord('M'));r.until(ret);cancel_cycles=delta_cycles(clock,ticks(r))
  assert r.read(0x4c06,1)==b'\2'and r.read(0x4c1c,1)==b'\1'
  assert r.read(front,len(visible))==visible,'cancelled frame became visible'
  assert r.command('Z2,4c41,1')=='OK';assert r.command('c')=='S05'and r.read(0x4c41,1)==b'Z';r.command('z2,4c41,1')
  def basic_key(value):
   vector=int.from_bytes(r.read(0xa000,2),'big');r.until(vector);monitor(r,f'input key {value} 1')
   for _ in range(128):
    returned=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(returned)
    if r.registers()['a']==value:break
    r.until(vector)
   else:raise AssertionError('BASIC menu did not accept the real key')
   monitor(r,'input reset')
   if value!=13:
    for _ in range(128):
     r.until(vector);returned=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(returned)
     if r.registers()['a']==0:break
  basic_key(ord('5'));basic_key(13)
  index=4;mode=MODES[index];w,h,kind,sam,pia,length=GEOMETRY[index];labels=symbols(build/mode/'program.map');r.until(labels['coco_main']);entry=r.registers();ret=int.from_bytes(r.read(entry['s'],2),'big')
  packet,image=frame();assert packet[4]==4,'menu did not select PMODE 4'
  # Enter interrupts a circle, then presents only the palette change.
  r.until(labels['random_draw_begin']);assert r.read(0x4c07,1)==b'\1'
  r.until(labels['coco_basic_poll']);endpoll=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(endpoll);r.until(labels['coco_basic_poll'])
  clock=ticks(r);key(13);packet,image=frame();palette_cycles=delta_cycles(clock,ticks(r));assert packet[7]==2 and packet[5]==1
  r.until(labels['coco_basic_poll']);key(ord('Q'));r.until(ret);assert r.registers()['x']==0 and r.read(0x4c06,1)==b'\0'
  assert r.command('Z2,4c40,1')=='OK';assert r.command('c')=='S05'and r.read(0x4c40,1)==b'B'
 (out/'timings.json').write_text(json.dumps(timings,indent=2)+'\n')
 report=dict(status='PASS',storage=args.storage,disk_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),checks=reports,menu_selection=True,menu_during_circle=True,cancelled_frame_hidden=True,cancel_cycles=cancel_cycles,palette_interrupt_cycles=palette_cycles)
 (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
 meta=json.loads((build/'manifest.json').read_text());meta['status']='PASS';meta.setdefault('verification',{})[args.storage]=str(out/'summary.json');(build/'manifest.json').write_text(json.dumps(meta,indent=2)+'\n')
 if args.publish:
  target=ROOT/'build/rust-coco-graphics-random.dsk'
  if target.exists():shutil.copy2(target,target.with_suffix('.dsk.previous'))
  shutil.copyfile(source,target);assert target.read_bytes()==source.read_bytes()
 print(out/'summary.json')
if __name__=='__main__':main()
