#!/usr/bin/env python3
"""Independent circle/text pixel oracle, native keyboard/ABI/video checks and publication."""
import argparse,hashlib,json,os,shutil,tempfile
from pathlib import Path
from coco import CoCo
from smoke import symbols
from bench_measure import monitor,ticks,delta_cycles
from std_disk_gate import prepare,release
from hdbdos import firmware,ide_image
from render_graphics_tour import png
ROOT=Path(__file__).resolve().parents[1]
def oracle(scene):
 # Independent geometric equation: a one-pixel annulus of radius 77, sampled
 # at pixel centers. This does not invoke coco-graphics or decode its RLE.
 cx,cy=scene['center'];radius=scene['radius'];inner=(2*radius-1)**2;outer=(2*radius+1)**2
 assert (cx,cy,radius)==(128,96,77)
 black=[inner<4*((x-cx)**2+(y-cy)**2)<=outer for y in range(192)for x in range(256)]
 assert [f['columns']for f in scene['fonts']]==[32,40,41,51]
 for font in scene['fonts']:
  glyphs={g[0]:g[1:]for g in font['glyphs']};labels={g[0]:g[1:]for g in font['label_glyphs']}
  text=[];sample_x=[]
  for code,x,y,w,h,header in font['placements']:
   assert x%2==0 and h>=5
   if not header:
    text.append(chr(code));sample_x.append(x)
    assert (w,h)==(font['width'],font['height'])and y==font['y']
   rows=labels[code]if header else glyphs[code]
   for yy,bits in enumerate(rows):
    for xx in range(w):
     if bits&(128>>xx):
      assert 0<=x+xx<256 and 0<=y+yy<192;offset=(y+yy)*256+x+xx
      assert not black[offset],'ink overlaps the circle or another character'
      black[offset]=True
  assert ''.join(text)=='Olá, Crustáceos!'
  assert all(b-a==font['advance']for a,b in zip(sample_x,sample_x[1:]))
 result=bytearray(b'\xff'*6144)
 for offset,value in enumerate(black):
  if value:result[offset//8]&=~(128>>(offset%8))
 return bytes(result)
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--storage',choices=['decb-floppy','floppy','ide'],default='decb-floppy');p.add_argument('--publish',action='store_true');a=p.parse_args()
 build=a.build.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);scene=json.loads((build/'scene.json').read_text());wanted=oracle(scene);original=(build/'circle-fonts.dsk').read_bytes()
 os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');rom=firmware(out/'firmware',base=0xff70 if a.storage=='floppy'else 0xff50)if a.storage!='decb-floppy'else None
 if a.storage=='ide':artifact=out/'test.img';artifact.write_bytes(ide_image({0:prepare(original)},count=1));kind='hdbdos'
 else:artifact=out/'test.dsk';artifact.write_bytes(prepare(original));kind='hdbdos-floppy'if a.storage=='floppy'else'decb'
 labels=symbols(build/'program.map')
 with CoCo(artifact,out/'xroar.log',kind,pseudo_regs=True,firmware_rom=rom)as machine:
  r=machine.remote;r.sock.settimeout(90);release(r);r.until(labels['coco_main']);entry=r.registers();app_return=int.from_bytes(r.read(entry['s'],2),'big');irq=r.read(0x10c,3)
  r.write(0x2600,b'\xa5'*16);r.until(labels['circle_demo_draw']);before=r.registers();packet=r.read(before['x'],10)
  assert packet[:4]==b'\x0e\x00\x18\x00' and packet[8:]==b'\0\xff'
  assert r.read(int.from_bytes(packet[4:6],'big'),int.from_bytes(packet[6:8],'big'))==bytes(scene['runs'])
  end=int.from_bytes(r.read(before['s'],2),'big');start=ticks(r);r.until(end);cycles=delta_cycles(start,ticks(r));after=r.registers()
  assert after['x']==0 and after['s']==before['s']+2 and all(after[n]==before[n]for n in ['y','u','dp'])
  assert after['sam']&7==6 and (after['sam']>>3)&127==7
  assert r.read(0xff22,1)[0]&0xf8==0xf0,'not green PMODE 4'
  image=r.read(0xe00,6144);assert image==wanted,'circle/font pixel mismatch';assert r.read(0x2600,16)==b'\xa5'*16
  (out/'frame.bin').write_bytes(image)
  r.until(labels['coco_basic_poll']);monitor(r,'input reset');end=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(end)
  assert r.read(0xe00,6144)==image,'stationary scene changed'
  # C changes colors in place; Space/Enter keep the four-size scene visible.
  for ignored in [32,13]:
   r.until(labels['coco_basic_poll']);monitor(r,f'input key {ignored} 1');keyret=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(keyret);monitor(r,'input reset')
   r.breakpoint(app_return);r.breakpoint(labels['circle_demo_draw'])
   try:r.until(labels['coco_basic_poll'])
   finally:r.breakpoint(app_return,False);r.breakpoint(labels['circle_demo_draw'],False)
   assert r.read(0xe00,6144)==image
  monitor(r,'input reset');keyret=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(keyret)
  r.until(labels['coco_basic_poll']);monitor(r,'input key 67 1');r.until(labels['circle_demo_draw']);monitor(r,'input reset')
  color_job=r.read(r.registers()['x'],10);assert color_job[8:]==b'\xff\0'
  colorret=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(colorret)
  assert r.read(0xe00,6144)==bytes(v^255 for v in image),'C did not recolor the scene'
  r.until(labels['coco_basic_poll']);monitor(r,'input reset');keyret=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(keyret)
  r.until(labels['coco_basic_poll']);monitor(r,'input key 27 1');r.until(app_return);returned=r.registers();monitor(r,'input reset')
  assert returned['s']==entry['s']+2 and returned['dp']==entry['dp']and returned['x']==0
  assert r.read(0x10c,3)==irq and r.registers()['sam']&7==0
  assert r.command('Z2,2701,1')=='OK';assert r.command('c')=='S05'and r.read(0x2701,1)==b'B'
 rows=[b''.join(bytes((0,200,50)if image[(y//2)*32+x//16]&(128>>((x//2)%8))else(0,0,0))for x in range(512))for y in range(384)]
 png(out/'preview.png',rows);shutil.copyfile(out/'preview.png',build/'preview.png')
 report=dict(status='PASS',storage=a.storage,columns=[32,40,41,51],same_screen=True,center=[128,96],radius=77,green_background=True,even_character_origins=True,returned_to_basic=True,color_key=True,paint_cycles=cycles,disk_sha256=hashlib.sha256(original).hexdigest())
 (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
 manifest_path=build/'manifest.json';manifest=json.loads(manifest_path.read_text());manifest['status']='VERIFIED';manifest.setdefault('verification',{})[a.storage]=str(out/'summary.json');manifest_path.write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n')
 if a.publish:
  backup=None
  for source,destination in [('circle-fonts.dsk','rust-coco-circle-fonts.dsk'),('circle-fonts.img','rust-coco-circle-fonts.img')]:
   target=ROOT/'build'/destination
   if target.exists():
    if backup is None:backup=Path(tempfile.mkdtemp(prefix='circle-fonts-backup-',dir=ROOT/'build'))
    shutil.copy2(target,backup/destination)
   stage=target.with_name(target.name+'.updating');shutil.copyfile(build/source,stage);os.replace(stage,target);assert target.read_bytes()==(build/source).read_bytes()
  print('Published build/rust-coco-circle-fonts.dsk and .img')
 print('PASS:',a.storage,'four fonts on one green screen; center=(128,96), radius=77; BASIC return')
if __name__=='__main__':main()
