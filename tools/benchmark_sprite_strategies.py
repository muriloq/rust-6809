#!/usr/bin/env python3
"""Independently qualify and time each opaque rendering strategy in all three modes."""
import argparse,hashlib,json,os,statistics,re
from pathlib import Path
from coco import CoCo
from smoke import symbols
from bench_measure import monitor,ticks,delta_cycles
from std_disk_gate import prepare,release
from test_sprites_demo import oracle,check_motion
ROOT=Path(__file__).resolve().parents[1]
STRATEGIES=['runtime-shift','cache-generic','cache-unrolled','cache-stack','dirty-rect-unrolled','dirty-strips-unrolled','dirty-strips-stack','dirty-skip-stack','lazy-strips-unrolled','lazy-strips-stack','lazy-strips-skip-stack','dirty-strips-rust-cache','opaque-pixels','dirty-rect-stack-clear','dirty-strips-stack-clear']
def write(r,address,data):
 for off in range(0,len(data),256):r.write(address+off,data[off:off+256])
def abi(r,labels,mode):
 original=r.registers();repeat={'pmode3':2,'pmode4':1,'sg24':4}[mode];widths={'pmode3':[4,5,8,9],'pmode4':[2,3,4,5],'sg24':[8,9,16,17]}[mode];reports=[]
 for kind in ['words','stack']:
  for width in widths:
   if f'sprite_{kind}_{width}'not in labels:continue
   before=bytes([0x80 if mode=='sg24'else 0])*6144;source=bytes((i*43+19)&255 for i in range(width*4));expected=bytearray(before)
   for row in range(4):
    for rep in range(repeat):expected[(7+row*repeat+rep)*32+3:(7+row*repeat+rep)*32+3+width]=source[row*width:(row+1)*width]
   write(r,0xe00,before);write(r,0x4400,source);r.write(0x4c60,(0xee3).to_bytes(2,'big')+b'\x44\0'+bytes([4,width,repeat]));r.write(0x4300,b'\x4c\xc0')
   for k,v in dict(x=0x4c60,y=0x1234,u=0x5678,s=0x4300,pc=labels[f'sprite_{kind}_{width}'],cc=original['cc']|0x50).items():r.set_register(k,v)
   start=ticks(r);r.until(0x4cc0);cycles=delta_cycles(start,ticks(r));after=r.registers();assert after['y']==0x1234 and after['u']==0x5678 and after['dp']==original['dp'] and after['s']==0x4302,(kind,width,after)
   assert r.read(0xe00,6144)==expected,(kind,width)
   reports.append(dict(kernel=kind,width=width,cycles=cycles))
 unit={'pmode3':4,'pmode4':8,'sg24':2}[mode]
 for phase in range(unit):
  if f'sprite_cache_{phase}'not in labels:continue
  stride,rows=3,4;source=bytes((i*83+37)&255 for i in range(12))if mode!='sg24'else bytes((128|((i%8)<<4)|[0,5,10,15][i%4])if i%4 else 128 for i in range(12));width=stride+(phase!=0);expected=bytearray([128 if mode=='sg24'else 0])*(width*rows)
  for row in range(rows):
   for pixel in range(stride*unit):
    byte=source[row*stride+pixel//unit];dx=phase+pixel;at=row*width+dx//unit
    if mode=='sg24':
     color=(8|((byte>>4)&7))if byte&(10 if pixel%2==0 else 5)else 0;mask=10 if dx%2==0 else 5
     if color:expected[at]=128|((color&7)<<4)|(expected[at]&15)|mask
     else:
      bits=expected[at]&15&~mask;expected[at]=((expected[at]&0xf0)|bits)if bits else 128
    else:
     shift=(unit-1-pixel%unit)*(8//unit);color=(byte>>shift)&((1<<(8//unit))-1);shift=(unit-1-dx%unit)*(8//unit);expected[at]|=color<<shift
  write(r,0x4400,source);write(r,0x47f8,bytes([0x55])*(len(expected)+16));r.write(0x4c60,b'\x48\0\x44\0'+bytes([stride,rows]));r.write(0x4300,b'\x4c\xc0')
  for k,v in dict(x=0x4c60,y=0x1234,u=0x5678,s=0x4300,pc=labels[f'sprite_cache_{phase}'],cc=original['cc']|0x50).items():r.set_register(k,v)
  start=ticks(r);r.until(0x4cc0);cycles=delta_cycles(start,ticks(r));after=r.registers();assert after['y']==0x1234 and after['u']==0x5678 and after['dp']==original['dp'] and after['s']==0x4302
  assert r.read(0x47f8,len(expected)+16)==bytes([0x55])*8+expected+bytes([0x55])*8,('cache',mode,phase)
  reports.append(dict(kernel='cache',phase=phase,cycles=cycles))
 for name in ['sprite_clear_rect','sprite_clear_rect_stack']:
  if name not in labels:continue
  for width in [0,1,2,3,4,5,6,8,9,16,17]:
   before=bytes([0x55])*6144;expected=bytearray(before);value=128 if mode=='sg24'else 0
   for row in range(4):expected[(7+row)*32+3:(7+row)*32+3+width]=bytes([value])*width
   write(r,0xe00,before);r.write(0x4c60,b'\x0e\xe3'+bytes([width,4,value]));r.write(0x4300,b'\x4c\xc0')
   for k,v in dict(x=0x4c60,y=0x1234,u=0x5678,s=0x4300,pc=labels[name],cc=original['cc']|0x50).items():r.set_register(k,v)
   start=ticks(r);r.until(0x4cc0);cycles=delta_cycles(start,ticks(r));after=r.registers();assert after['y']==0x1234 and after['u']==0x5678 and after['dp']==original['dp'] and after['s']==0x4302
   assert r.read(0xe00,6144)==expected,(name,mode,width)
   reports.append(dict(kernel=name,width=width,cycles=cycles))
 for k in ['cc','a','b','dp','x','y','u','s','pc']:r.set_register(k,original[k])
 return reports
def key(r,labels,value):
 r.until(labels['coco_basic_poll']);monitor(r,'input reset')
 for _ in range(64):
  monitor(r,f'input key {value} 1');end=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(end);accepted=r.registers()['b']==value;monitor(r,'input reset')
  if accepted:return
  r.until(labels['coco_basic_poll'])
 raise AssertionError('ROM keyboard did not accept key')
def main():
 p=argparse.ArgumentParser(__doc__)
 p.add_argument('--build',type=Path,required=True)
 p.add_argument('--output',type=Path,required=True)
 p.add_argument('--strategies',type=lambda text:[int(i) for i in text.split(',')])
 p.add_argument('--frames',type=int,default=48)
 p.add_argument('--qualify',action='store_true')
 a=p.parse_args()
 manifest=json.loads((a.build/'manifest.json').read_text())
 supported=manifest.get('strategies',[*range(12),13,14])
 strategies=a.strategies or supported
 if not strategies or any(strategy not in supported for strategy in strategies):
  p.error(f"build supports opaque strategies {supported}")
 if a.frames<5:
  p.error('at least five frames are required to measure timeout recovery')
 out=a.output
 out.mkdir(parents=True,exist_ok=False)
 os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
 disk=out/'test.dsk'
 disk.write_bytes(prepare((a.build/'sprites-demo.dsk').read_bytes()))
 results=[]
 for strategy in strategies:
  print('strategy',strategy,STRATEGIES[strategy],flush=True)
  with CoCo(disk,out/f'{strategy}.log','decb',pseudo_regs=True,input_text='1\r')as machine:
   r=machine.remote;r.sock.settimeout(60);release(r)
   for case in manifest['modes']:
    mode=case['mode'];scene=case.get('scene',manifest['scene']);directory=case.get('directory',mode)
    folder=a.build/directory
    labels=symbols(folder/'program.map');r.until(labels['coco_main']);entry=r.registers();ret=int.from_bytes(r.read(entry['s'],2),'big')
    probes=abi(r,labels,mode)if strategy==0 or a.qualify else[]
    r.write(0x4c30,bytes([0xa5,strategy]));samples=[];last=None
    for frame in range(a.frames):
     r.until(labels['sprites_draw_begin']);packet=r.read(0x4c00,38);assert packet[:4]==b'SPRT' and packet[23]==strategy
     check_motion(mode,packet,frame,scene)
     assert r.registers()['sam']&0x1800==0,'SAM is not in fixed slow mode'
     back=int.from_bytes(packet[21:23],'big');front=((r.registers()['sam']>>3)&127)*512;assert {front,back}=={0xe00,0x2600}
     visible=r.read(front,6144)
     if frame==0:assert visible==bytes([0x80 if mode=='sg24'else 0])*6144
     expected=oracle(mode,packet);sample={'frame':frame};start=ticks(r)
     if a.qualify and frame==0:monitor(r,'trace 1')
     assert r.command(f'Z2,{front:x},1800')=='OK'
     try:
      for phase in ['cache','clear','blit']:
       r.until(labels[f'sprites_{phase}_begin']);clock=ticks(r);r.until(labels[f'sprites_{phase}_end']);sample[phase]=delta_cycles(clock,ticks(r))
      r.until(labels['sprites_draw_end'])
     finally:r.command(f'z2,{front:x},1800')
     if a.qualify and frame==0:monitor(r,'trace 0')
     sample['draw']=delta_cycles(start,ticks(r));packet=r.read(0x4c00,32);sample['rebuilt']=packet[24];sample['skipped']=packet[25]
     actual=r.read(back,6144)
     assert actual==expected,(strategy,mode,frame,[(i,x,y)for i,(x,y)in enumerate(zip(actual,expected))if x!=y][:12])
     assert r.read(front,6144)==visible
     if frame==0:(out/f'{strategy}-{scene}-{mode}.bin').write_bytes(actual)
     # Exercise a real bounded-wait timeout for every strategy/mode.
     if frame==3:
      r.command('Z3,ff03,1');r.command('c');r.command('c');poll=r.registers()['pc']-2;ins=r.read(poll,2);assert ins in [b'\xe6\x84',b'\xa6\x84'],ins.hex();r.write(poll,b'\xc6\0'if ins[0]==0xe6 else b'\x86\0');r.set_register('b'if ins[0]==0xe6 else'a',0);r.command('z3,ff03,1')
      r.until(labels['sprites_draw_begin']);r.write(poll,ins);assert r.read(0x4c1f,1)==b'\1';assert r.read(front,6144)==visible;assert((r.registers()['sam']>>3)&127)*512==front
      r.until(labels['sprites_draw_end']);assert r.read(back,6144)==expected
     if a.qualify and frame==0:
      r.command('Z3,ff03,1');low=False
      for _ in range(4096):
       assert r.command('c')=='S05';status=r.read(0xff03,1)[0];low=low or not(status&128)
       if low and status&128:break
      else:raise AssertionError('new FS edge absent')
      assert r.registers()['cc']&0x50==0x50;edge=ticks(r);r.command('z3,ff03,1');r.command('Z2,ffc6,10');assert r.command('c')=='S05';latency=delta_cycles(edge,ticks(r));assert latency<1500 and r.registers()['cc']&0x50==0x50;r.command('z2,ffc6,10');sample['fs_to_sam']=latency
     r.until(labels['sprites_present']);now=ticks(r)
     assert ((r.registers()['sam']>>3)&127)*512==back
     if last is not None and frame!=3:sample['frame_interval']=delta_cycles(last,now)
     last=now;samples.append(sample)
    key(r,labels,32);r.until(ret);assert r.registers()['x']==0
    binary=folder/'test.bin'
    row=dict(scene=scene,entry_sp=entry['s'],build=str(a.build),binary_directory=directory,binary_bytes=binary.stat().st_size,binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),strategy=strategy,name=STRATEGIES[strategy],mode=mode,status='PASS',samples=samples,abi=probes)
    row['mean']={k:statistics.mean(s[k]for s in samples if k in s)for k in ['cache','clear','blit','draw','frame_interval']};row['fps']=894886/row['mean']['frame_interval'];results.append(row);print(scene,mode,{k:round(v)for k,v in row['mean'].items()},round(row['fps'],2),flush=True)
    (out/'summary.json').write_text(json.dumps(dict(status='RUNNING',results=results),indent=2)+'\n')
   if manifest['scene']=='both':
    first=manifest['modes'][0]
    labels=symbols(a.build/first['directory']/'program.map')
    r.until(labels['coco_main'])
    r.until(labels['sprites_draw_begin'])
    check_motion(first['mode'],r.read(0x4c00,38),0,first['scene'])
 if a.qualify:
  for strategy in strategies:
   minimum=65535
   with (out/f'{strategy}.log').open()as log:
    for line in log:
     if m:=re.search(r'\bs=([0-9a-f]{4})\b',line):minimum=min(minimum,int(m[1],16))
   assert minimum<65535
   for row in results:
    if row['strategy']==strategy:row['observed_minimum_sp']=minimum;row['observed_stack_bytes']=row['entry_sp']+2-minimum
 (out/'summary.json').write_text(json.dumps(dict(status='PASS',disk_sha256=hashlib.sha256(disk.read_bytes()).hexdigest(),results=results),indent=2)+'\n')
if __name__=='__main__':main()
