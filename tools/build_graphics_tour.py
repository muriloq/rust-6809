#!/usr/bin/env python3
"""Build the nine O2/fat-LTO overlays and one returning HDB-DOS demo disk."""
import argparse,concurrent.futures,hashlib,json,shutil,subprocess,sys
from pathlib import Path
from ebdt_disk import disk_image,read_files
from hdbdos import ide_image
from font_notices import disk_files,provenance
ROOT=Path(__file__).resolve().parents[1]
MODES=['pmode0','pmode1','pmode2','pmode3','pmode4','sg4','sg8','sg12','sg24']
LOADER=b'''10 PCLEAR 7\r20 CLEAR 200,&H3EFF\r30 M=0\r40 CLS:PRINT "SPACE MODE ENTER SIZE C COLOR"\r50 POKE &H2700,2\r55 POKE &H2702,RND(256)-1:POKE &H2703,RND(256)-1\r60 LOADM "G"+CHR$(48+M)+".BIN"\r70 EXEC\r80 IF PEEK(&H2700)=1 THEN 130\r90 IF PEEK(&H2700)<>0 THEN PRINT "ERRO NO MODULO":END\r100 M=M+1:IF M=9 THEN M=0\r110 GOTO 50\r130 CLS:PRINT "ATE MAIS, CRUSTACEOS!"\r140 POKE &H2701,66:END\r'''
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,default=ROOT/'build/graphics-tour-demo');p.add_argument('--jobs',type=int,default=4);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 def build(job):
  index,mode=job;folder=out/mode
  command=[sys.executable,'tools/cargo_coco.py','--manifest-path','examples/graphics-tour/Cargo.toml','--target','decb','--release','--console-buffer','--features',mode,'--output',str(folder)]
  with (out/(mode+'.log')).open('w')as log:subprocess.run(command,cwd=ROOT,stdout=log,stderr=log,check=True)
  metadata=next(folder.glob('cargo/**/font-subsets.json'));shutil.copyfile(metadata,folder/'fonts.json')
  data=json.loads(metadata.read_text())
  binary=folder/'test.bin'
  row=dict(index=index,mode=mode,file='G'+str(index)+'.BIN',bytes=binary.stat().st_size,sha256=sha(binary),package=str(folder),font_bytes=data['font_bytes'],pages=len(data['pages']),command=command)
  print(mode,row['bytes'],'bytes',flush=True);return row
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs)as pool:rows=list(pool.map(build,enumerate(MODES)))
 files=[('DEMO.BAS',0,255,LOADER),('TEST.BAS',0,255,b'10 RUN "DEMO"\r')]
 files +=disk_files()
 files +=[(r['file'],2,0,(Path(r['package'])/'test.bin').read_bytes())for r in rows]
 disk=disk_image(files);decoded=read_files(disk)
 for name,_,_,data in files:assert decoded[name]['data']==data,name
 (out/'demo.dsk').write_bytes(disk);(out/'demo-hdbdos.img').write_bytes(ide_image({0:disk},count=1))
 readme=(ROOT/'examples/graphics-tour/README.md').read_text()
 (out/'README.md').write_text(readme)
 report=dict(status='BUILT',font_sources=provenance(),phrase='Hello Crustáceos!',scroll=False,controls=dict(mode='Space',size='Enter',colors='C',exit='Esc/Break'),automatic_advance=False,font_presets=dict(sg4_sg8='Udzu 3x3 microfont',sg12_sg24='Another Tiny Pixel Font 3x5',other='rust-coco 5x7',columns51='Another Tiny Pixel Font PT-BR extension',monospaced=True,pmode4_columns=[16,32,40,41,51]),square_font_dots=True,modes=rows,optimization=dict(rust='O2',lto='fat',codegen_units=1,panic='abort',heap_bytes=0),disk_sha256=sha(out/'demo.dsk'),ide_sha256=sha(out/'demo-hdbdos.img'),source_sha256={str(p.relative_to(ROOT)):sha(p)for p in (ROOT/'examples/graphics-tour').rglob('*')if p.is_file()and p.suffix in ('.rs','.toml')})
 (out/'manifest.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n');print(out/'demo.dsk')
if __name__=='__main__':main()
