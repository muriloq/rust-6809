#!/usr/bin/env python3
"""Build the one-screen PMODE 4 circle/font demo, independently of the mode tour."""
import argparse,hashlib,json,shutil,subprocess,sys
from pathlib import Path
from ebdt_disk import disk_image,read_files
from hdbdos import ide_image
from font_notices import disk_files,provenance
ROOT=Path(__file__).resolve().parents[1]
LOADER=b'''10 PCLEAR 7\r20 CLEAR 200,&H3EFF\r30 CLS:PRINT "CIRCULO R77 / QUATRO FONTES"\r40 LOADM "CIRCLE.BIN"\r50 EXEC\r60 POKE &H2701,66\r70 END\r'''
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,default=ROOT/'build/circle-fonts-demo');p.add_argument('--reuse-build',action='store_true');a=p.parse_args();out=a.output.resolve()
 if not a.reuse_build:
  out.mkdir(parents=True,exist_ok=False)
  with (out/'compile.log').open('w')as log:
   subprocess.run([sys.executable,'tools/cargo_coco.py','--manifest-path','examples/circle-fonts/Cargo.toml','--target','decb','--release','--console-buffer','--output',str(out)],cwd=ROOT,stdout=log,stderr=log,check=True)
 elif not(out/'test.bin').is_file():p.error('--reuse-build requires a compiled test.bin')
 metadata=next((out/'cargo').glob('**/scene.json'));shutil.copyfile(metadata,out/'scene.json')
 files=[('DEMO.BAS',0,255,LOADER),('TEST.BAS',0,255,b'10 RUN "DEMO"\r'),('CIRCLE.BIN',2,0,(out/'test.bin').read_bytes())]+disk_files()
 disk=disk_image(files);decoded=read_files(disk)
 for name,_,_,data in files:assert decoded[name]['data']==data
 (out/'circle-fonts.dsk').write_bytes(disk);(out/'circle-fonts.img').write_bytes(ide_image({0:disk},count=1))
 shutil.copyfile(ROOT/'examples/circle-fonts/README.md',out/'README.md')
 report=dict(status='BUILT',font_sources=provenance(),phrase='Olá, Crustáceos!',columns=[32,40,41,51],same_screen=True,controls=dict(colors='C',exit='Esc/Break'),mode='PMODE4',background='green',ink='black',center=[128,96],radius=77,radius_requested=76.8,binary_bytes=(out/'test.bin').stat().st_size,binary_sha256=sha(out/'test.bin'),disk_sha256=sha(out/'circle-fonts.dsk'),ide_sha256=sha(out/'circle-fonts.img'),optimization=dict(rust='O2',lto='fat',codegen_units=1,heap_bytes=0,framebuffer_bytes=6144),source_sha256={str(p.relative_to(ROOT)):sha(p)for p in (ROOT/'examples/circle-fonts').rglob('*')if p.suffix in('.rs','.toml')})
 (out/'manifest.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n');print(out/'circle-fonts.dsk');print(report['binary_bytes'],'bytes; O2 + fat LTO')
if __name__=='__main__':main()
