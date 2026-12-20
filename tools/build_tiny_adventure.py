#!/usr/bin/env python3
"""Build Tiny Adventure and a full-csv compatibility probe with reproducible 16-bit adaptations."""
import argparse,csv,hashlib,json,os,shutil,subprocess,sys,zlib
from pathlib import Path
from ebdt_disk import disk_image,read_files
from tiny_adventure_index import rust_index
from tiny_adventure_images import encode_image,decode_image,RLE_HEAD,DEFLATE_HEAD
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(argv,log):
 with log.open('w')as out:subprocess.run([str(x)for x in argv],cwd=ROOT,env=dict(os.environ,COCO_PROJECT_ROOT=str(ROOT)),stdout=out,stderr=subprocess.STDOUT,check=True)
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--compression',choices=['rle','deflate'],default='rle');p.add_argument('--source',type=Path,default=ROOT/'tiny_adventure');p.add_argument('--images',type=Path,default=Path('/mnt/c/Users/mqueiroz/OneDrive - NVIDIA Corporation/Área de Trabalho/rust-tiny-adventure/SG24'));p.add_argument('--output',type=Path,default=ROOT/'build/tiny-adventure-release');p.add_argument('--sysroot',type=Path,default=ROOT/'build/std-tiny-adventure4-min/sysroot');a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);up=a.source.resolve();assert(up/'story.csv').is_file(),'clone https://github.com/emicastro/tiny_adventure first'
 port=ROOT/'ports/tiny-adventure';project=out/'source';(project/'src').mkdir(parents=True);(project/'csv_probe/src').mkdir(parents=True)
 for src,dst in [('Cargo.toml','Cargo.toml'),('Cargo.lock','Cargo.lock'),('game.rs','src/main.rs'),('Cargo.probe.toml','csv_probe/Cargo.toml'),('Cargo.probe.lock','csv_probe/Cargo.lock'),('csv_probe.rs','csv_probe/src/main.rs')]:shutil.copyfile(port/src,project/dst)
 manifest=project/'Cargo.toml';manifest.write_text(manifest.read_text().replace('../../crates/',str(ROOT/'crates')+'/'))
 shutil.copyfile(port/'build.rs',project/'build.rs')
 shutil.copyfile(port/'raster.S',project/'src/raster.S')
 shutil.copyfile(port/'inflate.c',project/'src/inflate.c')
 shutil.copyfile(port/'inflate.S',project/'src/inflate.S')
 shutil.copyfile(port/'rle.S',project/'src/rle.S')
 shutil.copyfile(up/'story.csv',project/'story.csv')
 shutil.copyfile(port/'story.pt-BR.csv',project/'story.pt-BR.csv')
 english=list(csv.reader((project/'story.csv').open(encoding='utf-8'),delimiter=';'));portuguese=list(csv.reader((project/'story.pt-BR.csv').open(encoding='utf-8'),delimiter=';'))
 assert len(english)==len(portuguese),'translation record count differs'
 for en,pt in zip(english,portuguese):
  assert len(en)==len(pt)==4 and [en[i]for i in [0,1,3]]==[pt[i]for i in [0,1,3]],'translation changed types, tags or health'
  pt[2].encode('latin1') # Every character must be supported by the font.
 index_source,story_indexes=rust_index((project/'story.csv').read_bytes(),(project/'story.pt-BR.csv').read_bytes())
 (project/'src/story_index.rs').write_text(index_source)
 (out/'story-index.json').write_text(json.dumps(dict(zip(['en','pt-BR'],story_indexes)),indent=2)+'\n')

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
 for name,manifest in [('game',project/'Cargo.toml'),('probe',project/'csv_probe/Cargo.toml')]:run([sys.executable,'tools/cargo_std.py','--manifest-path',manifest,'--release','--sysroot',sysroot,'--output',out/name,*(['--console-buffer']if name!='probe'else[]),*(['--features','deflate']if name=='game'and a.compression=='deflate'else[])],out/(name+'-build.log'))
 stories=[('STORY.CSV',1,0,(project/'story.csv').read_bytes()),('STORYPT.CSV',1,0,(project/'story.pt-BR.csv').read_bytes())]
 pictures=[];image_records=[]
 for number,row in enumerate(english,1):
  if row[0].strip()!='SITUATION':continue
  source=a.images.resolve()/f'SC{number:02}.BIN';raw=source.read_bytes()
  assert len(raw)==6154 and raw[:5]==b'\0\x18\0\x0e\0','expected SG24 DECB image: '+str(source)
  pixels=raw[5:-5];assert all(b&128 and (b>>2)&3==b&3 for b in pixels),'noncanonical SG24 image'
  crop=pixels[48*32:];assert len(crop)==4608
  data=encode_image(crop,a.compression);assert decode_image(data,a.compression)==crop
  name=f'SC{number:02}.'+('RLE'if a.compression=='rle'else'SGZ');pictures.append((name,1,0,data));image_records.append(dict(compression=a.compression,container='u16be compressed length + payload',compressed_bytes=len(data)-2,stored_bytes=len(data),compressed_sha256=hashlib.sha256(data).hexdigest(),uncompressed_bytes=len(crop),tag=row[1].strip(),record=number,source=source.name,disk=name,source_y=48,lines=144,sha256=hashlib.sha256(crop).hexdigest()))
 assert len(image_records)==16
 disk=out/'game/test.dsk';files=read_files(disk.read_bytes());image=disk_image([(n,f['type'],f['ascii'],f['data'])for n,f in files.items()]+stories+pictures);disk.write_bytes(image);shutil.copyfile(disk,out/'test.dsk');(out/'images.json').write_text(json.dumps(image_records,indent=2)+'\n')
 decoded=read_files(image)
 for name,_,_,data in pictures:assert decoded[name]['data']==data
 report=dict(status='BUILT',source_repository='https://github.com/emicastro/tiny_adventure',story_sha256=sha(up/'story.csv'),portuguese_story_sha256=sha(port/'story.pt-BR.csv'),languages=['pt-BR','en'],csv_version='1.4.0',serde_core_version='1.0.230',heap_bytes=4096,csv_buffer_bytes=256,display='144 SG24 lines + 48 PMODE4/40 lines',images=image_records,keyboard='IRQ matrix scanning; immediate choices, arrows and paged scrolling',colors='green text on dark green (PMODE4 CSS0)',storage='indexed external CSV via std::io::Seek and Read::read_exact; 16 cropped compressed SG24 images',story_index=story_indexes,story_index_source_sha256=sha(project/'src/story_index.rs'),compression=dict(format=a.compression,container_header_bytes=2,raw_bytes=4608*len(image_records),compressed_bytes=sum(r['compressed_bytes']for r in image_records),stored_bytes=sum(r['stored_bytes']for r in image_records)),image_staging_static_bytes=(RLE_HEAD if a.compression=='rle'else DEFLATE_HEAD),image_staging_heap_bytes=max(max(0,r['compressed_bytes']-(RLE_HEAD if a.compression=='rle'else DEFLATE_HEAD))for r in image_records),image_staging_reserved_console_bytes=0,transition='old SG24 illustration and native VDG loading footer; clear only after disk close and text rendering',raster_sync='FS rising; masked HS SYNC; per-scanline AG blanking over footer borders',borders='black on all four sides; dark green text background',redraw_background='black native SG4 at 0x0400; BASIC spaces restored on exit',optimization='Oz + fat LTO (libm O2)',panic='status 101, no formatted diagnostics',game_disk_sha256=sha(out/'test.dsk'),probe_disk_sha256=sha(out/'probe/test.dsk'),source_sha256={str(f.relative_to(port)):sha(f)for f in port.iterdir()if f.is_file()});(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(out/'test.dsk')
if __name__=='__main__':main()
