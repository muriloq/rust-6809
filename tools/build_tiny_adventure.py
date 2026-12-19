#!/usr/bin/env python3
"""Build Tiny Adventure and a full-csv compatibility probe with reproducible 16-bit adaptations."""
import argparse,csv,hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
from ebdt_disk import disk_image,read_files
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(argv,log):
 with log.open('w')as out:subprocess.run([str(x)for x in argv],cwd=ROOT,env=dict(os.environ,COCO_PROJECT_ROOT=str(ROOT)),stdout=out,stderr=subprocess.STDOUT,check=True)
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--source',type=Path,default=ROOT/'tiny_adventure');p.add_argument('--output',type=Path,default=ROOT/'build/tiny-adventure-release');p.add_argument('--sysroot',type=Path,default=ROOT/'build/std-tiny-adventure4-min/sysroot');a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);up=a.source.resolve();assert(up/'story.csv').is_file(),'clone https://github.com/emicastro/tiny_adventure first'
 port=ROOT/'ports/tiny-adventure';project=out/'source';(project/'src').mkdir(parents=True);(project/'csv_probe/src').mkdir(parents=True)
 for src,dst in [('Cargo.toml','Cargo.toml'),('Cargo.lock','Cargo.lock'),('game.rs','src/main.rs'),('Cargo.probe.toml','csv_probe/Cargo.toml'),('Cargo.probe.lock','csv_probe/Cargo.lock'),('csv_probe.rs','csv_probe/src/main.rs')]:shutil.copyfile(port/src,project/dst)
 manifest=project/'Cargo.toml';manifest.write_text(manifest.read_text().replace('../../crates/',str(ROOT/'crates')+'/'))
 shutil.copyfile(port/'build.rs',project/'build.rs')
 shutil.copyfile(up/'story.csv',project/'story.csv')
 shutil.copyfile(port/'story.pt-BR.csv',project/'story.pt-BR.csv')
 english=list(csv.reader((project/'story.csv').open(encoding='utf-8'),delimiter=';'));portuguese=list(csv.reader((project/'story.pt-BR.csv').open(encoding='utf-8'),delimiter=';'))
 assert len(english)==len(portuguese),'translation record count differs'
 for en,pt in zip(english,portuguese):
  assert len(en)==len(pt)==4 and [en[i]for i in [0,1,3]]==[pt[i]for i in [0,1,3]],'translation changed types, tags or health'
  pt[2].encode('latin1') # Every character must be supported by the font.

 registry=ROOT/'.tools/cargo/registry/src/index.crates.io-1949cf8c6b5b557f'
 # A first build can fetch the pinned upstream crates; source copies below
 # are patched independently, preserving Cargo's shared registry originals.
 missing=any(not(registry/(name+'-'+version)).is_dir()for name,version in [('csv','1.4.0'),('serde_core','1.0.230')])
 if missing:
  seed=out/'fetch';(seed/'src').mkdir(parents=True);(seed/'src/main.rs').write_text('fn main(){}')
  (seed/'Cargo.toml').write_text('[package]\nname="coco-adventure-fetch"\nversion="0.0.0"\nedition="2021"\n[dependencies]\ncsv="=1.4.0"\nserde_core="=1.0.230"\n')
  env=dict(os.environ,CARGO_HOME=str(ROOT/'.tools/cargo'),RUSTC=str(ROOT/'.tools/bootstrap/bin/rustc'))
  with(out/'fetch.log').open('w')as log:subprocess.run([str(ROOT/'.tools/bootstrap/bin/cargo'),'fetch','--manifest-path',str(seed/'Cargo.toml')],env=env,cwd=ROOT,stdout=log,stderr=log,check=True)
 for name,version in [('csv','1.4.0'),('serde_core','1.0.230')]:
  source=registry/(name+'-'+version)
  if not source.is_dir():raise RuntimeError('missing Cargo cache '+str(source)+'; fetch the pinned dependencies first')
  shutil.copytree(source,project/'vendor'/name)
 f=project/'vendor/csv/Cargo.toml';text=f.read_text();needle='[dependencies.serde_core]\nversion = "1.0.221"';assert needle in text;f.write_text(text.replace(needle,needle+'\ndefault-features = false\nfeatures = ["alloc"]'))
 f=project/'vendor/serde_core/src/private/size_hint.rs';text=f.read_text();needle='const MAX_PREALLOC_BYTES: usize = 1024 * 1024;';assert needle in text;f.write_text(text.replace(needle,'const MAX_PREALLOC_BYTES: usize = if usize::BITS < 32 { isize::MAX as usize } else { 1_048_576u32 as usize };'))
 f=project/'vendor/csv/src/deserializer.rs';text=f.read_text()
 for name in ['try_positive_integer128','try_negative_integer128','try_positive_integer128_bytes','try_negative_integer128_bytes']:text=text.replace('fn '+name+'(','#[inline]\nfn '+name+'(')
 f.write_text(text)
 env=dict(os.environ,CARGO_HOME=str(ROOT/'.tools/cargo'),RUSTC=str(ROOT/'.tools/bootstrap/bin/rustc'))
 for manifest in [project/'Cargo.toml',project/'csv_probe/Cargo.toml']:
  cmd=[str(ROOT/'.tools/bootstrap/bin/cargo'),'fetch','--locked','--manifest-path',str(manifest)]
  with(out/'fetch-locked.log').open('a')as log:
   attempt=subprocess.run(cmd+['--offline'],env=env,cwd=ROOT,stdout=log,stderr=log)
   if attempt.returncode:subprocess.run(cmd,env=env,cwd=ROOT,stdout=log,stderr=log,check=True)
 sysroot=a.sysroot.resolve();meta=sysroot.parent/'build.json'
 if not meta.exists():run([sys.executable,'tools/build_std.py','--heap-bytes','4096','--minimal-panic','--output',sysroot.parent],out/'std-build.log')
 config=json.loads(meta.read_text());assert config['heap_bytes']==4096 and config['banked'] and config.get('minimal_panic'),'requires 4 KiB heap all-RAM std sysroot'
 for name,manifest in [('game',project/'Cargo.toml'),('sg24',project/'Cargo.toml'),('probe',project/'csv_probe/Cargo.toml')]:run([sys.executable,'tools/cargo_std.py','--manifest-path',manifest,'--release','--sysroot',sysroot,'--output',out/name,*(['--console-buffer']if name!='probe'else[]),*(['--features','sg24']if name=='sg24'else[])],out/(name+'-build.log'))
 stories=[('STORY.CSV',1,0,(project/'story.csv').read_bytes()),('STORYPT.CSV',1,0,(project/'story.pt-BR.csv').read_bytes())]
 combined=[];bank=None
 for mode,filename in [('game','PM4'),('sg24','SG24')]:
  disk=out/mode/'test.dsk';files=read_files(disk.read_bytes());disk.write_bytes(disk_image([(n,f['type'],f['ascii'],f['data'])for n,f in files.items()]+stories))
  if bank is None:bank=files['BANK.BIN']['data']
  else:assert bank==files['BANK.BIN']['data']
  combined.extend([(filename+'.DAT',1,0,files['PROGRAM.DAT']['data']),(filename+'.BAS',0,255,files['TEST.BAS']['data'].replace(b'PROGRAM.DAT',(filename+'.DAT').encode()))])
 menu=b'10 CLS:PRINT "TINY ADVENTURE":PRINT\r20 PRINT "1 - PMODE 4 / 40":PRINT "2 - SG24":PRINT "Q - BASIC"\r30 A$=INKEY$:IF A$="" THEN 30\r40 IF A$="1" THEN RUN"PM4"\r50 IF A$="2" THEN RUN"SG24"\r60 IF A$="Q" THEN END\r70 GOTO 30\r'
 (out/'test.dsk').write_bytes(disk_image([('TEST.BAS',0,255,menu),('BANK.BIN',2,0,bank)]+combined+stories))
 report=dict(status='BUILT',source_repository='https://github.com/emicastro/tiny_adventure',story_sha256=sha(up/'story.csv'),portuguese_story_sha256=sha(port/'story.pt-BR.csv'),languages=['pt-BR','en'],csv_version='1.4.0',serde_core_version='1.0.230',heap_bytes=4096,csv_buffer_bytes=256,display=['PMODE4/40','SG24/15 uppercase'],keyboard='firmware polling with immediate single-key choices',colors='black on light green',storage='one scene at a time, external STORY.CSV',optimization='Oz + fat LTO (libm O2)',panic='status 101, no formatted diagnostics',game_disk_sha256=sha(out/'test.dsk'),pmode4_disk_sha256=sha(out/'game/test.dsk'),sg24_disk_sha256=sha(out/'sg24/test.dsk'),probe_disk_sha256=sha(out/'probe/test.dsk'),source_sha256={str(f.relative_to(port)):sha(f)for f in port.iterdir()if f.is_file()});(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(out/'test.dsk')
if __name__=='__main__':main()
