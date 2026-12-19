#!/usr/bin/env python3
"""Build an NTSC CoCo 1/2 proof: SG24 picture + PMODE 4/40 footer."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
from ebdt_disk import disk_image,read_files
ROOT=Path(__file__).resolve().parents[1]
def package(out,image):
 data=image.read_bytes()
 if len(data)==6154:
  assert data[:5]==b'\0\x18\0\x0e\0' and data[-5:-2]==b'\xff\0\0';raw=data[5:-5]
 else:assert len(data)==6144;raw=data
 assert all(b&128 and (b>>2)&3==b&3 for b in raw),'SG24 image must be canonical'
 scene=b'\0\x18\0\x0e\0'+raw+b'\xff\0\0\0\0'
 basic=b'10 PCLEAR 7\r20 CLEAR 200,&H3EFF\r25 CLS:PRINT "SG24 + PMODE4 / 40":PRINT "Q: BASIC"\r30 LOADM "SCENE.BIN"\r40 LOADM "TEST.BIN"\r50 EXEC\r60 POKE &H3E10,66\r'
 binary=(out/'test.bin').read_bytes();imagebytes=disk_image([('TEST.BAS',0,255,basic),('TEST.BIN',2,0,binary),('SCENE.BIN',2,0,scene)]);(out/'test.dsk').write_bytes(imagebytes);files=read_files(imagebytes);assert files['SCENE.BIN']['data'][5:-5]==raw
 report=dict(status='BUILT',platform='NTSC CoCo 1/2, Disk BASIC/HDB-DOS',image=str(image),image_sha256=hashlib.sha256(raw).hexdigest(),split=144,sg24_lines=144,pmode4_lines=48,columns=40,rows=4,cell=[6,10],text_origin=[8,148],framebuffer_address=0xe00,framebuffer_bytes=6144,controls={'Q':'return to BASIC'},optimization='O2 + fat LTO',binary_bytes=len(binary),disk_sha256=hashlib.sha256(imagebytes).hexdigest());(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(out/'test.dsk')
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--image',type=Path,default=ROOT/'build/tiny-adventure-sg24-images-final/SC01.BIN');p.add_argument('--output',type=Path,default=ROOT/'build/mixed-sg24-pmode4');a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 with(out/'build.log').open('w')as log:subprocess.run([sys.executable,'tools/cargo_coco.py','--manifest-path','examples/mixed-sg24-pmode4/Cargo.toml','--target','decb','--release','--console-buffer','--output',str(out)],cwd=ROOT,stdout=log,stderr=log,check=True)
 package(out,a.image.resolve())
if __name__=='__main__':main()
