#!/usr/bin/env python3
"""Native per-glyph differential tests: all modes/phases, colors, edges and ABI.

Loads every generated instruction from a real DECB disk. GDB changes only
input bytes and framebuffer patterns, never program code.
"""
import argparse,json,os,subprocess
from pathlib import Path
from compile_fonts import generate,GEOMETRY
from ebdt_disk import disk_image
from coco import CoCo
from smoke import symbols
from std_disk_gate import prepare,release
from bench_measure import ticks,delta_cycles
ROOT=Path(__file__).resolve().parents[1]
def command(argv,log):
 with log.open('a')as out:subprocess.run([str(a)for a in argv],stdout=out,stderr=out,check=True)
def source(folder,name):return json.loads(next(folder.glob(f'cargo/**/{name}/source.json')).read_text())
def oracle(data,mode,src,code,x,y,sx,sy,fg,bg):
 w,h,kind=GEOMETRY[mode];rows=next(g[1:]for g in src['glyphs']if g[0]==code);result=bytearray(data)
 for yy in range(src['height']*sy):
  for xx in range(src['width']*sx):
   px,py=x+xx,y+yy;color=fg if rows[yy//sy]&(128>>(xx//sx))else bg
   if kind==0:o=py*(w//8)+px//8;mask=128>>(px%8)
   elif kind==1:o=py*(w//4)+px//4;mask=3<<((3-px%4)*2)
   elif kind==2:o=(py//2)*32+px//2;mask=1<<(3-(py%2)*2-px%2)
   else:o=py*32+px//2;mask=10 if px%2==0 else 5
   result[o]=(result[o]&~mask)|(color&mask)
   if kind>=2:result[o]=(result[o]&15)|(bg&0xf0)
 return bytes(result)
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--demo-build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);reports=[]
 os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
 for mode,(w,h,kind)in GEOMETRY.items():
  folder=out/mode;folder.mkdir();src=source(a.demo_build,'micro'if mode in ('sg4','sg8')else'tiny'if kind>=2 else'large');text='HE'if mode in ('sg4','sg8')else'Há'
  from math import gcd
  px,py=256//w,192//h;unit=gcd(px,py);sx,sy=py//unit,px//unit
  asm,rust,manifest=generate(src,mode,text,'glyph',1,sx,sy);(folder/'font.S').write_text(asm);(folder/'font.rs').write_text(rust)
  routines=manifest['routines'];names=[r['symbol']for r in routines]
  c='struct P{unsigned char *destination;unsigned char foreground,background;};\n'+''.join('extern void '+n+'(struct P*);\n'for n in names)
  c+='typedef void(*F)(struct P*);\nstatic F table[]={'+','.join(names)+'};\n__attribute__((noinline))void test_ready(void){__asm__ volatile("nop");}\n__attribute__((noinline))void test_done(void){__asm__ volatile("nop");}\nint main(void){volatile unsigned char *m=(void*)0x2700;for(;;){test_ready();struct P p={(void*)((unsigned int)m[1]*256+m[2]),m[3],m[4]};table[m[0]](&p);test_done();}}\n'
  (folder/'test.c').write_text(c)
  command([ROOT/'tools/mc6809-decb-clang','-O2',folder/'font.S',folder/'test.c','-Wl,-Map='+str(folder/'program.map'),'-o',folder/'test.bin'],folder/'compile.log')
  disk=disk_image([('TEST.BIN',2,0,(folder/'test.bin').read_bytes()),('TEST.BAS',0,255,b'10 PCLEAR 7\r20 CLEAR 200,&H3EFF\r30 LOADM "TEST.BIN"\r40 EXEC\r')]);(folder/'test.dsk').write_bytes(prepare(disk));labels=symbols(folder/'program.map');count=0;cycles=[]
  with CoCo(folder/'test.dsk',folder/'xroar.log','decb',pseudo_regs=True)as machine:
   r=machine.remote;r.sock.settimeout(90);release(r)
   for i,item in enumerate(routines):
    xp,yp=item['x_phase'],item['y_phase'];ppb=(8,4,2,2)[kind];gw,gh=src['width']*sx,src['height']*sy
    colors=[(0,255),(255,0),(255,255)]if kind==0 else[(f*85,b*85)for f in range(4)for b in range(4)]if kind==1 else[(0x80|(ink<<4)|f,0x80|(ink<<4)|(f^15))for ink in range(8)for f in (0,15)]
    for x,y in [(16+xp,4+yp),((w-gw-xp)//ppb*ppb+xp,(h-gh-yp)//(2 if kind==2 else 1)*(2 if kind==2 else 1)+yp)]:
     for fg,bg in colors:
      r.until(labels['test_ready']);initial=bytes((n*73+count*13)&255 for n in range(6144));
      for start_offset in range(0,6144,256):r.write(0xe00+start_offset,initial[start_offset:start_offset+256])
      offset=(y//2)*32+x//2 if kind==2 else y*(w//ppb)+x//ppb;destination=0xe00+offset
      r.write(0x2700,bytes([i,destination>>8,destination&255,fg,bg]));r.until(labels[item['symbol']]);before=r.registers();ret=int.from_bytes(r.read(before['s'],2),'big');start=ticks(r);r.until(ret);cycles.append(delta_cycles(start,ticks(r)));after=r.registers()
      assert all(after[k]==before[k]for k in ['y','u','dp'])and after['s']==before['s']+2,'ABI corruption'
      actual=r.read(0xe00,6144);expected=oracle(initial,mode,src,item['code'],x,y,sx,sy,fg,bg)
      assert actual==expected,(mode,item['symbol'],x,y,fg,bg,next(j for j,(v,e)in enumerate(zip(actual,expected))if v!=e));r.until(labels['test_done']);count+=1
  reports.append(dict(mode=mode,cases=count,routines=len(routines),binary_bytes=(folder/'test.bin').stat().st_size,min_cycles=min(cycles),max_cycles=max(cycles)));print(mode,count,'native cases PASS',flush=True)
 (out/'summary.json').write_text(json.dumps(dict(status='PASS',cases=sum(r['cases']for r in reports),modes=reports),indent=2)+'\n')
if __name__=='__main__':main()
