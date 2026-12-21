#!/usr/bin/env python3
"""Build three sprite demos and one Disk BASIC menu disk from checked-in frames."""
import argparse,concurrent.futures,hashlib,json,subprocess,sys
from pathlib import Path
from ebdt_disk import disk_image,read_files
ROOT=Path(__file__).resolve().parents[1]
MODES=['pmode3','pmode4','sg24']
LOADER=b'''10 PCLEAR 8\r20 CLEAR 200,&H43FF\r30 CLS:POKE &H4C41,90:PRINT "RUST COCO SPRITES"\r40 PRINT "1 PMODE3  2 PMODE4  3 SG24"\r50 PRINT "DRAGON SPIDER WASP"\r60 PRINT "ANIMATION AND COLLISIONS"\r70 PRINT "SPACE NEXT  M MENU"\r75 PRINT "M MENU  Q/ESC BASIC"\r80 INPUT "MODE (0 BASIC)";N\r90 IF N=0 THEN 190\r100 IF N<1 OR N>3 OR N<>INT(N) THEN 80\r110 M=N-1\r120 POKE &H4C41,0:LOADM "G"+CHR$(48+M)+".BIN"\r130 EXEC\r140 A=PEEK(&H4C06)\r150 IF A=1 THEN M=M+1:IF M=3 THEN M=0\r160 IF A=1 THEN 120\r170 IF A=2 THEN 30\r190 POKE &H4C40,66:END\r'''
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(__doc__)
 p.add_argument('--output',type=Path)
 p.add_argument('--jobs',type=int,default=3)
 p.add_argument('--invaders',action='store_true')
 renderer=p.add_mutually_exclusive_group()
 for option in ('reference','transparent','benchmarks','rust-cache'):
  renderer.add_argument('--'+option,action='store_true')
 a=p.parse_args()
 default='sprites-invaders' if a.invaders else 'sprites-demo'
 out=(a.output or ROOT/'build'/default).resolve()
 out.mkdir(parents=True,exist_ok=False)
 features=[name for name,enabled in (
  ('reference-renderer',a.reference),('transparent',a.transparent),
  ('benchmarks',a.benchmarks),('invaders',a.invaders),('rust-cache',a.rust_cache),
 ) if enabled]
 strategies=([*range(11),*([11] if not a.invaders else []),13,14] if a.benchmarks
             else [12] if a.reference else [11] if a.rust_cache else [] if a.transparent else [8])
 def build(item):
  index,mode=item;folder=out/mode
  with (out/(mode+'.log')).open('w')as log:
   subprocess.run([sys.executable,'tools/cargo_coco.py','--manifest-path','examples/sprites/Cargo.toml',
                   '--target','decb','--release','--graphics-double-buffer',
                   '--features',','.join([mode,*features]),'--output',str(folder)],
                  cwd=ROOT,stdout=log,stderr=log,check=True)
  # The DECB flat writer chooses an empty low-RAM LUT section as origin,
  # but emits no bytes for the gap before DP. Normalize only this exact layout.
  binary=folder/'test.bin';data=bytearray(binary.read_bytes())
  if data[3:5]==bytes.fromhex('4400'):
   lines=(folder/'program.map').read_text().splitlines()
   sections={c[4]:(int(c[0],16),int(c[2],16)) for line in lines if len(c:=line.split())==5 and c[4] in ('.coco_lut','.dp','.text','.data')}
   assert sections['.coco_lut'][1]==0 and sections['.dp']==(0x4d00,256)
   assert data[0x105:0x108]==bytes.fromhex('10ef8d'), 'unexpected startup encoding'
   data[3:5]=bytes.fromhex('4d00');binary.write_bytes(data)
  assert int.from_bytes(data[3:5],'big')+int.from_bytes(data[1:3],'big')<=0x8000,'sprite program overlaps BASIC ROM'
  row=dict(index=index,mode=mode,binary_bytes=(folder/'test.bin').stat().st_size,sha256=sha(folder/'test.bin'));print(mode,row['binary_bytes'],flush=True);return row
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs)as pool:rows=list(pool.map(build,enumerate(MODES)))
 loader=LOADER.replace(b'DRAGON SPIDER WASP',b'INVADERS: FIVE ANIMATED SPRITES') if a.invaders else LOADER
 files=[('DEMO.BAS',0,255,loader),('TEST.BAS',0,255,b'10 RUN "DEMO"\r')]+[(f'G{i}.BIN',2,0,(out/m/'test.bin').read_bytes())for i,m in enumerate(MODES)]
 disk=disk_image(files);decoded=read_files(disk)
 for n,_,_,data in files:assert decoded[n]['data']==data
 (out/'sprites-demo.dsk').write_bytes(disk)
 meta=dict(status='BUILT',scene='invaders'if a.invaders else'critters',motion_range=[4,4],strategies=strategies,renderer='pixels'if a.reference else'assembly',transparent=a.transparent,benchmarks=a.benchmarks,modes=rows,disk_sha256=sha(out/'sprites-demo.dsk'),controls=dict(mode='Space',menu='M',exit='Q/Esc',selection='1-3; 0 exits'),optimization=dict(opt_level=2,firmware_display_opt_level='z',lto='fat',codegen_units=1),coordinates="native pixels",aspect_ratio="4:3",physical_pixel_reference=[256,192],double_buffered=True,vsync=True,lookup_tables=False,interruptible_drawing=False,square_pixel_sprites=True,sprite_row_repeats=dict(pmode3=2,pmode4=1,sg24=4),heap_bytes=0,framebuffer_bytes=12288)
 (out/'manifest.json').write_text(json.dumps(meta,indent=2)+'\n');print(out/'sprites-demo.dsk')
if __name__=='__main__':main()
