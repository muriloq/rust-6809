#!/usr/bin/env python3
"""Build nine live primitive demos and a Space-driven Disk BASIC/HDB-DOS launcher."""
import argparse,concurrent.futures,hashlib,json,subprocess,sys
from pathlib import Path
from ebdt_disk import disk_image,read_files
ROOT=Path(__file__).resolve().parents[1]
MODES=['pmode0','pmode1','pmode2','pmode3','pmode4','sg4','sg8','sg12','sg24']
LOADER=b'''10 PCLEAR 8\r20 CLEAR 200,&H43FF\r30 CLS:POKE &H4C41,90:PRINT "RUST COCO RANDOM PRIMITIVES"\r40 PRINT "1 PMODE0  2 PMODE1  3 PMODE2"\r50 PRINT "4 PMODE3  5 PMODE4  6 SG4"\r60 PRINT "7 SG8     8 SG12    9 SG24"\r70 PRINT "SPACE NEXT  ENTER PALETTE"\r75 PRINT "M MENU  Q/ESC BASIC"\r80 INPUT "MODE (0 BASIC)";N\r90 IF N=0 THEN 190\r100 IF N<1 OR N>9 OR N<>INT(N) THEN 80\r110 M=N-1\r120 POKE &H4C41,0:LOADM "G"+CHR$(48+M)+".BIN"\r130 EXEC\r140 A=PEEK(&H4C06)\r150 IF A=1 THEN M=M+1:IF M=9 THEN M=0\r160 IF A=1 THEN 120\r170 IF A=2 THEN 30\r190 POKE &H4C40,66:END\r'''
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,default=ROOT/'build/graphics-random');p.add_argument('--jobs',type=int,default=3);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 def build(item):
  index,mode=item;folder=out/mode
  with (out/(mode+'.log')).open('w')as log:subprocess.run([sys.executable,'tools/cargo_coco.py','--manifest-path','examples/graphics-random/Cargo.toml','--target','decb','--release','--graphics-double-buffer','--features',mode,'--output',str(folder)],cwd=ROOT,stdout=log,stderr=log,check=True)
  row=dict(index=index,mode=mode,binary_bytes=(folder/'test.bin').stat().st_size,sha256=sha(folder/'test.bin'));print(mode,row['binary_bytes'],flush=True);return row
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs)as pool:rows=list(pool.map(build,enumerate(MODES)))
 files=[('DEMO.BAS',0,255,LOADER),('TEST.BAS',0,255,b'10 RUN "DEMO"\r')]+[(f'G{i}.BIN',2,0,(out/m/'test.bin').read_bytes())for i,m in enumerate(MODES)]
 disk=disk_image(files);decoded=read_files(disk)
 for n,_,_,data in files:assert decoded[n]['data']==data
 (out/'graphics-random.dsk').write_bytes(disk)
 meta=dict(status='BUILT',modes=rows,disk_sha256=sha(out/'graphics-random.dsk'),controls=dict(mode='Space',palette='Enter',menu='M',exit='Q/Esc',selection='1-9; 0 exits'),optimization=dict(opt_level=2,firmware_display_opt_level='z',lto='fat',codegen_units=1),coordinates="native for 4:3 modes, otherwise 256x192",aspect_ratio="4:3",physical_pixel_reference=[256,192],double_buffered=True,vsync=True,lookup_tables=True,interruptible_drawing=True,heap_bytes=0,framebuffer_bytes=12288)
 (out/'manifest.json').write_text(json.dumps(meta,indent=2)+'\n');print(out/'graphics-random.dsk')
if __name__=='__main__':main()
