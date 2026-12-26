#!/usr/bin/env python3
"""Build the stationary nine-mode, five-font ASM demo as two banks per mode."""
import argparse,concurrent.futures,hashlib,json,shutil,subprocess,sys
from pathlib import Path
from ebdt_disk import disk_image,read_files
from hdbdos import ide_image
from font_notices import disk_files,provenance
ROOT=Path(__file__).resolve().parents[1]
MODES=['pmode0','pmode1','pmode2','pmode3','pmode4','sg4','sg8','sg12','sg24']
ASSETS=ROOT/'examples/compiled-tour/fonts/pixel-it'
LOADER=b'''10 PCLEAR 7\r20 CLEAR 200,&H3EFF\r30 M=0:B=0:POKE &H2702,0\r40 CLS:PRINT "SPACE MODE ENTER FONT C COLOR"\r50 POKE &H2700,255\r60 LOADM "G"+CHR$(65+M*2+B)+".BIN"\r70 EXEC\r80 R=PEEK(&H2700):IF R=1 THEN 150\r90 IF R=2 THEN B=B+1:IF B=2 THEN B=0\r100 IF R=2 THEN 50\r110 IF R<>0 THEN PRINT "ERRO NO MODULO":END\r120 B=0:M=M+1:IF M=9 THEN M=0\r130 GOTO 50\r150 CLS:PRINT "ATE MAIS, CRUSTACEOS!"\r160 POKE &H2701,66:END\r'''
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,default=ROOT/'build/pixel-it-tour');p.add_argument('--jobs',type=int,default=4);p.add_argument('--reuse-build',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=a.reuse_build)
 jobs=[(i,mode,bank)for i,mode in enumerate(MODES)for bank in ('base','pixel')]
 def build(job):
  index,mode,bank=job;folder=out/(mode+'-'+bank);features=mode+(',pixel'if bank=='pixel'else'')
  command=[sys.executable,'tools/cargo_coco.py','--manifest-path','examples/compiled-tour/Cargo.toml','--target','decb','--release','--console-buffer','--features',features,'--output',str(folder)]
  if not(a.reuse_build and (folder/'test.bin').exists()):
   with (out/(mode+'-'+bank+'.log')).open('w')as log:subprocess.run(command,cwd=ROOT,stdout=log,stderr=log,check=True)
  metadata=next(folder.glob('cargo/**/plans.json'));shutil.copyfile(metadata,folder/'fonts.json');data=json.loads(metadata.read_text());binary=folder/'test.bin';scene=index*2+(bank=='pixel')
  row=dict(index=index,scene=scene,bank=bank,mode=mode,file='G'+chr(65+scene)+'.BIN',bytes=binary.stat().st_size,sha256=sha(binary),package=str(folder),pages=len(data['pages']),command=command)
  print(mode,bank,row['bytes'],'bytes',flush=True);return row
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs)as pool:rows=list(pool.map(build,jobs))
 files=[('DEMO.BAS',0,255,LOADER),('TEST.BAS',0,255,b'10 RUN "DEMO"\r')]
 fonts_notice=('Another Tiny Pixel Font by Alasse Earfalas: CC0-1.0.\r'
  'https://alasseearfalas.itch.io/another-tiny-pixel-font-mono-3x5\r'
  'rust-coco 5x7: original MIT OR Apache-2.0 font.\r'
  'Pixel It 5x4, 5x5, 7x5: Maria Beatrice Barberis / NOW IN TIME.\r'
  'CC BY-NC-ND 3.0 per original packages. See PIXELIT.TXT.\r'
  'https://creativecommons.org/licenses/by-nc-nd/3.0/\r').encode()
 files +=[('FONTS.TXT',0,255,fonts_notice)]
 notice=(ASSETS/'ORIGINAL-README.txt').read_text()+'\nSource: https://nowintime.itch.io/pixel-it-gameboy-font\nOriginal packages accompany rust-coco-pixel-it-demo.zip. No glyph designs changed.\n'
 files +=[('PIXELIT.TXT',0,255,notice.replace('\n','\r').encode())]
 files +=[(r['file'],2,0,(Path(r['package'])/'test.bin').read_bytes())for r in rows]
 granules=sum((len(d)+2303)//2304 for _,_,_,d in files);print('Disk allocation:',granules,'of 68 granules',flush=True)
 disk=disk_image(files);decoded=read_files(disk)
 for name,_,_,data in files:assert decoded[name]['data']==data,name
 (out/'demo.dsk').write_bytes(disk);(out/'demo-hdbdos.img').write_bytes(ide_image({0:disk},count=1));shutil.copyfile(ROOT/'examples/compiled-tour/README.md',out/'README.md')
 report=dict(status='BUILT',font_sources=provenance(),pixel_it_sources=json.loads((ASSETS/'sources.json').read_text()),phrase='Hello Crustáceos!',pixel_it_phrase='Hello Crustaceos!',scroll=False,controls=dict(mode='Space',font='Enter',colors='C',exit='Esc/Break'),automatic_advance=False,automatic_colors=False,per_character_asm=True,font_presets=dict(every_mode=['Another Tiny 3x5','rust-coco 5x7','Pixel It 5x4','Pixel It 5x5','Pixel It 7x5'],pmode4_columns=[16,32,40,41,51],monospaced=True),square_font_dots=True,scenes=rows,granules=granules,optimization=dict(rust='O2',lto='fat',codegen_units=1,panic='abort',heap_bytes=0,video_bytes_max=6144),disk_sha256=sha(out/'demo.dsk'),ide_sha256=sha(out/'demo-hdbdos.img'),generator_sha256={str(p.relative_to(ROOT)):sha(p)for p in [ROOT/'tools/compile_fonts.py',ROOT/'tools/compiled_tour_codegen.py']})
 (out/'manifest.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n');print(out/'demo.dsk')
if __name__=='__main__':main()
