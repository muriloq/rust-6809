#!/usr/bin/env python3
"""Stationary five-font tour: exact pixels, idle, C colors, bank/mode wrap and ABI."""
import argparse,hashlib,json,os,shutil
from pathlib import Path
from coco import CoCo
from smoke import symbols
from std_disk_gate import prepare,release
from bench_measure import ticks,delta_cycles,monitor
from hdbdos import firmware,ide_image
from compile_fonts import GEOMETRY
ROOT=Path(__file__).resolve().parents[1]
def expected(plan,page,fg,bg):
 w,h,kind=GEOMETRY[plan['mode']];n=w*h//(8 if kind==0 else 4 if kind in (1,2)else 2);out=bytearray([0x80 if kind>=2 else 0])*n
 for g in page['placements']:
  for yy in range(g['height']*g['sy']):
   for xx in range(g['cell_width']):
    x,y=g['x']+xx,g['y']+yy
    assert x<w and y<h
    ink=xx<g['width']*g['sx']and g['rows'][yy//g['sy']]&(128>>(xx//g['sx']));color=fg if ink else bg
    if kind==0:o=y*(w//8)+x//8;mask=128>>(x%8)
    elif kind==1:o=y*(w//4)+x//4;mask=3<<((3-x%4)*2)
    elif kind==2:o=(y//2)*32+x//2;mask=1<<(3-(y%2)*2-x%2)
    else:o=y*32+x//2;mask=10 if x%2==0 else 5
    out[o]=(out[o]&~mask)|(color&mask)
    if kind>=2:out[o]=(out[o]&15)|(bg&0xf0)
 return bytes(out)
def press(r,key):
 # Caller is stopped at the poll entry; finish one press and one neutral poll.
 monitor(r,f'input key {key} 1');end=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(end);monitor(r,'input reset')
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--storage',choices=['decb','ide','floppy'],default='decb');p.add_argument('--publish',action='store_true');a=p.parse_args();build=a.build.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);manifest=json.loads((build/'manifest.json').read_text());disk=(build/'demo.dsk').read_bytes();reports=[]
 os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');prepared=prepare(disk)
 if a.storage=='ide':artifact=out/'test.img';artifact.write_bytes(ide_image({0:prepared},count=1));kind='hdbdos';rom=firmware(out/'firmware')
 else:artifact=out/'test.dsk';artifact.write_bytes(prepared);kind='decb'if a.storage=='decb'else'hdbdos-floppy';rom=firmware(out/'firmware',base=0xff70)if a.storage=='floppy'else None
 style=0
 with CoCo(artifact,out/'xroar.log',kind,pseudo_regs=True,firmware_rom=rom)as machine:
  r=machine.remote;r.sock.settimeout(90);release(r)
  def entry_for(row):
   package=Path(row['package']);labels=symbols(package/'program.map');plan=json.loads((package/'fonts.json').read_text());r.until(labels['coco_main']);entry=r.registers();ret=int.from_bytes(r.read(entry['s'],2),'big');irq=r.read(0x10c,3);r.write(0x2600,b'\xa5'*16)
   faces={p['face']for p in plan['pages']};assert faces==({'tiny','large'}if row['bank']=='base'else{'pixel_5_4','pixel_5_5','pixel_7_5'})
   assert all(not(g['width']==3 and g['height']==3)for p in plan['pages']for g in p['placements'])
   return labels,plan,entry,ret,irq
  def check_frame(labels,plan,page_index):
   r.until(labels['fast_render_frame']);reg=r.registers();job=r.read(reg['x'],12);fg,bg,index,tick=job[8:12];assert index==page_index and tick==style and fg!=bg,(plan['mode'],index,page_index,tick,style)
   if plan['kind']>=2:assert fg&0xf0==bg&0xf0 and fg&0x80 and bg&0x80
   frame_ret=int.from_bytes(r.read(reg['s'],2),'big');start=ticks(r);r.until(frame_ret);cycles=delta_cycles(start,ticks(r));after=r.registers();assert after['s']==reg['s']+2 and all(after[k]==reg[k]for k in ['dp','y','u'])
   actual=r.read(0xe00,int.from_bytes(job[2:4],'big'));assert actual==expected(plan,plan['pages'][page_index],fg,bg),(plan['mode'],plan['bank'],page_index)
   assert r.read(0x2600,16)==b'\xa5'*16;r.until(labels['coco_basic_poll']);monitor(r,'input reset')
   # An idle poll must neither redraw nor return, and must leave video stable.
   r.breakpoint(labels['fast_render_frame'])
   try:
    poll_end=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(poll_end);r.until(labels['coco_basic_poll'])
   finally:r.breakpoint(labels['fast_render_frame'],False)
   assert r.read(0xe00,len(actual))==actual,'idle changed pixels'
   return actual,dict(foreground=fg,background=bg,tick=tick,paint_cycles=cycles)
  def leave(ret,entry,irq,flag):
   r.until(ret);returned=r.registers();assert returned['s']==entry['s']+2 and returned['dp']==entry['dp']and r.read(0x10c,3)==irq;assert r.read(0x2700,1)==bytes([flag]);assert r.read(0x2702,1)==bytes([style])
  for mode_index in range(9):
   for bank_index in range(2):
    row=manifest['scenes'][mode_index*2+bank_index];labels,plan,entry,ret,irq=entry_for(row);records=[]
    for number,page in enumerate(plan['pages']):
     image,frame=check_frame(labels,plan,number);(out/f'{row["mode"]}-{row["bank"]}-{number}.bin').write_bytes(image);frames=[frame]
     if number==0:
      for _ in range(16 if plan['kind']>=2 else 4):
       press(r,67);style=(style+1)&255;image,frame=check_frame(labels,plan,number);frames.append(frame)
      assert len({(f['foreground'],f['background'])for f in frames})>1
     records.append(dict(page=number,face=page['face'],columns=page['columns'],frames=frames))
     press(r,13)
    leave(ret,entry,irq,2);reports.append(dict(mode=row['mode'],bank=row['bank'],pages=records));print(row['mode'],row['bank'],len(records),'stationary pages, C colors PASS',flush=True)
   # Enter from the last Pixel It page wraps back to the original fonts.
   row=manifest['scenes'][mode_index*2];labels,plan,entry,ret,irq=entry_for(row);check_frame(labels,plan,0);press(r,32);leave(ret,entry,irq,0)
  # Space from SG24 wraps modes back to PMODE 0; Esc exits the whole tour.
  row=manifest['scenes'][0];labels,plan,entry,ret,irq=entry_for(row);check_frame(labels,plan,0);press(r,27);leave(ret,entry,irq,1)
  assert r.command('Z2,2701,1')=='OK';assert r.command('c')=='S05'and r.read(0x2701,1)==b'B'
 report=dict(status='PASS',storage=a.storage,checks=reports,disk_sha256=hashlib.sha256(disk).hexdigest(),automatic_colors=False,idle_static=True,manual_colors=True,bank_wrap=True,mode_wrap=True,returned_to_basic=True)
 (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');manifest.setdefault('verification',{})[a.storage]=str(out/'summary.json');manifest['status']='VERIFIED';(build/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n')
 if a.publish:
  for base in ['rust-coco-pixel-it','rust-coco-compiled-colors']:
   for src,extension in [('demo.dsk','.dsk'),('demo-hdbdos.img','.img')]:
    target=ROOT/'build'/(base+extension)
    if target.exists():shutil.copy2(target,target.with_suffix(target.suffix+'.previous'))
    shutil.copyfile(build/src,target);assert target.read_bytes()==(build/src).read_bytes()
  import zipfile
  with zipfile.ZipFile(ROOT/'build/rust-coco-pixel-it-demo.zip','w',compression=zipfile.ZIP_DEFLATED)as z:
   z.write(build/'demo.dsk','rust-coco-pixel-it.dsk');z.write(build/'demo-hdbdos.img','rust-coco-pixel-it.img');z.write(build/'README.md','README.md')
   assets=ROOT/'examples/compiled-tour/fonts/pixel-it'
   for file in assets.iterdir():
    if file.suffix in ('.zip','.txt','.md'):z.write(file,'pixel-it-originals/'+file.name)
 print('PASS:',a.storage,'five font families, nine modes, static colors and bank cycling')
if __name__=='__main__':main()
