#!/usr/bin/env python3
"""Exhaust native glyph packet phases, attributes, colors and IRQ-safe ABI."""
import argparse,json,os
from pathlib import Path
from coco import CoCo
from smoke import symbols
from bench_measure import ticks,delta_cycles
from console_window_oracle import GEOMETRY,geometry
ROOT=Path(__file__).resolve().parents[1]
EXPAND=[0,3,12,15,48,51,60,63,192,195,204,207,240,243,252,255]
LAYOUTS=[('pmode4',8,32),('pmode4',6,42),('pmode4',4,51),('pmode2',4,32),('pmode2',6,21),('pmode3',4,32),('pmode3',6,21),('sg8',4,6),('sg8',6,3),('sg12',4,16),('sg12',6,10),('sg24',4,16),('sg24',6,10)]
def native(kind,code):return (255 if code else 0)if kind==0 else code*85 if kind==1 else 128 if code==0 else 143|((code&7)<<4)
def expected(mode,g,x,y,rows,width,flags,fg,bg,bottom):
 w,h,kind,_,_=GEOMETRY[mode];group=8 if kind==0 else 4 if kind==1 else 2;stride=w//group;buf=bytearray([native(kind,bg)])*(stride*h);left=(g['cw']-width-1)//2 if g['cw']>=8 and g['sx']==1 else 0
 def put(px,py,value):
  at=py*stride+px//group
  if kind<2:
   shift=(group-1-px%group)*(1 if kind==0 else 2);mask=(1 if kind==0 else 3)<<shift;buf[at]=(buf[at]&~mask)|(value<<shift)
  else:
   mask=10 if px%2==0 else 5;bits=(buf[at]&15&~mask)|(mask if value else 0);buf[at]=128 if not bits else 128|(((fg|bg)&7)<<4)|bits
 for yy in range(g['ch']):
  for xx in range(g['cw']):
   on=False
   if yy<len(rows)*g['sy'] and xx>=left and xx<left+width*g['sx']:
    r=yy//g['sy'];bits=0 if r>=len(rows)-bottom else rows[r]
    if flags&1 and width==5:bits|=bits>>1
    on=bool(bits&(128>>((xx-left)//g['sx'])))
   if yy==len(rows)*g['sy']+1:on=bool(flags&2 or flags&4 and (x+xx)%4!=3)
   put(x+xx,y+yy,fg if on else bg)
 return bytes(buf)
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();folder=a.build.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);labels=symbols(folder/'pmode4/program.map');os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');report=[]
 meta=json.loads((folder/'manifest.json').read_text());memory=meta['memory'];font=memory['font'];scratch=memory['glyph_cache'];stack=memory['stack_top'];sentinel=0x6500 if stack==0x64e0 else 0x3e00
 with CoCo(folder/'console-viewer.dsk',out/'native.log','decb',pseudo_regs=True,input_text='2\r')as m:
  r=m.remote;r.sock.settimeout(90);r.until(labels['coco_viewer_ready']);original=r.registers();assert original['sam']&0x1800==0
  def write(address,data):
   for at in range(0,len(data),256):r.write(address+at,data[at:at+256])
  for mode,pitch,columns in LAYOUTS:
   g=geometry(mode,pitch,columns);w,h,kind,_,_=GEOMETRY[mode];group=8 if kind==0 else 4 if kind==1 else 2;stride=w//group;data=bytes([0xf8,0x88,0xa8,0x70,0x88,0xf8,0xa8,0x50][:g['fh']]);r.write(font,data);count=0;durations=[]
   pairs=[(1,0),(0,1)]if kind==0 else[(3,0),(0,1),(1,2),(2,3)]if kind==1 else[(8,0),(0,10),(15,0)]
   for column in range(min(g['columns'],4)):
    x=g['x']+column*g['cw'];y=5;phase=x%group;rowbytes=(phase+g['cw']+group-1)//group;coverage=((65535<<(16-g['cw']))&65535)>>phase
    first,last=((coverage>>8)&255,coverage&255)if kind==0 else(EXPAND[coverage>>12],EXPAND[(coverage>>8)&15])if kind==1 else(15,15)
    left=(g['cw']-g['fw']-1)//2 if g['cw']>=8 and g['sx']==1 else 0
    for fg,bg in pairs:
     for flags in [0,1,2,3,4,5]:
      for bottom in [0,2]:
       dst=0xe00+y*stride+x//group;shift=left if kind==3 else(phase+left)*(2 if kind==1 else 1)
       packet=dst.to_bytes(2,'big')+font.to_bytes(2,'big')+bytes([stride,len(data),g['sy'],rowbytes,stride-rowbytes,4 if kind==3 and g['sx']==3 else kind,shift,first,first if rowbytes==1 else last,native(kind,fg),native(kind,bg),(255<<(8-g['fw']))&255,int(bool(flags&1 and g['fw']==5)),1 if flags&2 else 2 if flags&4 else 0,x&3,bottom])
       want=expected(mode,g,x,y,data,g['fw'],flags,fg,bg,bottom);size=len(want);write(0xe00,bytes([native(kind,bg)])*size);r.write(0xdc0,b'\xa5'*64);r.write(0xe00+size,b'\x5a'*64);r.write(scratch,packet);r.write(stack-2,sentinel.to_bytes(2,'big'))
       for name,value in [('s',stack-2),('x',scratch),('y',0x1234),('u',0x5678),('pc',labels['coco_gfx_glyph'])]:r.set_register(name,value)
       before=ticks(r);r.until(sentinel);duration=delta_cycles(before,ticks(r));after=r.registers();actual=r.read(0xe00,size)
       if actual!=want:
        (out/'actual.bin').write_bytes(actual);(out/'expected.bin').write_bytes(want);raise AssertionError((mode,pitch,x,flags,fg,bg,bottom,next((i,a,b)for i,(a,b)in enumerate(zip(actual,want))if a!=b)))
       assert after['s']==stack and after['y']==0x1234 and after['u']==0x5678 and after['dp']==original['dp'] and after['cc']&0x50==original['cc']&0x50,'ABI/IRQ preservation'
       assert r.read(0xdc0,64)==b'\xa5'*64 and r.read(0xe00+size,64)==b'\x5a'*64,'glyph write escaped framebuffer';count+=1;durations.append(duration)
   report.append(dict(mode=mode,pitch=pitch,cases=count,min_cycles=min(durations),max_cycles=max(durations)));print(mode,pitch,count,'native glyph vectors PASS',flush=True)
 result=dict(status='PASS',cases=sum(row['cases']for row in report),IRQ_enabled=not bool(original['cc']&0x10),ABI_preserved=True,partial_bytes_preserved=True,rows=report);(out/'summary.json').write_text(json.dumps(result,indent=2)+'\n');print(out/'summary.json')
if __name__=='__main__':main()
