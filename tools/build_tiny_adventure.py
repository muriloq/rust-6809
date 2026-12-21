#!/usr/bin/env python3
"""Build Tiny Adventure and a full-csv compatibility probe with reproducible 16-bit adaptations."""
import argparse,csv,hashlib,json,os,re,shutil,struct,subprocess,sys,textwrap,zlib
from pathlib import Path
from ebdt_disk import disk_image,read_files
from tiny_adventure_index import pack_story, rust_index, validate_vault
from tiny_adventure_music import compile_ebdt_score, compile_score
from tiny_adventure_images import encode_image,decode_image,RLE_HEAD,DEFLATE_HEAD
ROOT=Path(__file__).resolve().parents[1]
OPENING_CAPTION='Come for the gold... Stay as BONES!'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(argv,log):
 with log.open('w')as out:subprocess.run([str(x)for x in argv],cwd=ROOT,env=dict(os.environ,COCO_PROJECT_ROOT=str(ROOT)),stdout=out,stderr=subprocess.STDOUT,check=True)

def loadm(payload,address):
 return struct.pack('>BHH',0,len(payload),address)+payload+struct.pack('>BHH',255,0,address)

def opening_caption():
 font=(ROOT/'crates/coco-graphics/src/font/another_tiny.rs').read_text()
 bitmap=re.search(r'pub static BITMAP:\[u8;\d+\]=\[(.*?)\];',font,re.S).group(1)
 glyphs=bytes(int(value,16) for value in re.findall(r'0x[0-9a-fA-F]{2}',bitmap))
 rows=[bytearray(32) for _ in range(24)]
 lines=textwrap.wrap(OPENING_CAPTION,width=16)
 if len(lines)>3:raise ValueError('opening caption exceeds the three-line panel')
 for y,line in zip((1,9,17),lines):
  start=(64-(4*len(line)-1))//2
  for i,char in enumerate(line):
   offset=(ord(char)-32)*6
   for j,bits in enumerate(glyphs[offset:offset+6]):
    for dot in range(3):
     if bits&(0x80>>dot):
      x=start+4*i+dot
      rows[y+j][x//2]|=0x05 if x&1 else 0x0a
 return bytes((0xc0|bits) if bits else 0x80 for row in rows for bits in row)

def narration(source,ffmpeg,out,port):
 rate=3930
 raw=subprocess.check_output([str(ffmpeg),'-v','error','-i',str(source),'-ac','1','-ar',str(rate),
                              '-af','highpass=f=100,lowpass=f=1750','-f','u8','pipe:1'])
 if not raw:raise ValueError('empty opening narration')
 fade=rate//40
 peak=max(abs(sample-128) for sample in raw)
 if peak==0:raise ValueError('silent opening narration')
 samples=[max(0,min(15,round(8+(sample-128)*7*min(i,len(raw)-1-i,fade)/(peak*fade))))
          for i,sample in enumerate(raw)]
 if len(samples)%2:samples.append(8)
 pcm=bytes((a<<4)|b for a,b in zip(samples[::2],samples[1::2]))
 (out/'goblin-voice.pcm').write_bytes(pcm)
 (out/'goblin-caption.sg24').write_bytes(opening_caption())
 binary=out/'goblin-voice.bin'
 run([ROOT/'.sources/lwtools/lwasm/lwasm','--6809','--format=raw',f'--includedir={out}',
      f'--symbol-dump={out/"goblin-voice.sym"}',f'--output={binary}',port/'goblin_voice.asm'],out/'voice-build.log')
 player=binary.read_bytes()
 if 0x3400+len(player)>0x7e00:raise ValueError('opening narration exceeds safe BASIC RAM')
 return loadm(player,0x3400),dict(source=source.name,sha256=sha(source),samples=len(samples),sample_rate=rate,
                                 caption=OPENING_CAPTION)

def read_scene_asset(path, context, *, sg24=False):
 try:
  data = path.read_bytes()
 except OSError as error:
  raise ValueError(f"{context}: cannot read {path}: {error.strerror}") from error
 if len(data) != 6154 or data[:5] != b'\0\x18\0\x0e\0' or data[-5:] != b'\xff\0\0\0\0':
  raise ValueError(f"{context}: {path} must be a 6144-byte DECB image at $0E00 with trailer FF00000000")
 pixels = data[5:-5]
 if sg24 and not all(b&128 and (b>>2)&3==b&3 for b in pixels):
  raise ValueError(f"{context}: {path} contains noncanonical SG24 pixels")
 return pixels

def prepare_pictures(a, entries):
 wobble = a.display in ('wobble-viewer', 'wobble-console')
 directory = (a.wobble_assets if wobble else a.images).resolve()
 suffix = '-WOBBLE.BIN' if wobble else '.BIN'
 scenes = []
 for entry in entries:
  path = directory / f"SC{entry['image']:02}{suffix}"
  context = f"{a.display} record {entry['image']} ({entry['tag']})"
  scenes.append((entry, path, read_scene_asset(path, context, sg24=not wobble)))
 if a.display == 'wobble-console':
  title = read_scene_asset(directory / 'title-goblin-king-console-wobblemode.BIN', 'wobble-console title')
 pictures=[];image_records=[];wobble_frames=[]
 for entry, source, pixels in scenes:
  number, tag = entry["image"], entry["tag"]
  if a.display in ('wobble-viewer','wobble-console'):
   pixels_out=pixels
   bundle_index=len(wobble_frames)
   if a.display=='wobble-console':pixels_out=pixels_out[48*32:]
   frame_size=len(pixels_out);wobble_frames.append(pixels_out)
   image_records.append(dict(display='wobblemode-full'if a.display=='wobble-viewer'else'wobblemode-bottom-144',container=f'raw {frame_size}-byte frame in WOBBLE.DAT',compressed_bytes=frame_size,stored_bytes=frame_size,compressed_sha256=hashlib.sha256(pixels_out).hexdigest(),uncompressed_bytes=frame_size,tag=tag,record=number,source=source.name,disk='WOBBLE.DAT',bundle_index=bundle_index,bundle_offset=bundle_index*frame_size,source_y=0 if a.display=='wobble-viewer'else 48,display_lines=192 if a.display=='wobble-viewer'else 144,sha256=hashlib.sha256(pixels_out).hexdigest()))
  else:
   pixels_out=pixels[48*32:];assert len(pixels_out)==4608
   data=encode_image(pixels_out,a.compression);assert decode_image(data,a.compression,len(pixels_out))==pixels_out
   name=f'SC{number:02}.'+('RLE'if a.compression=='rle'else'SGZ');pictures.append((name,1,0,data));image_records.append(dict(compression=a.compression,display=a.display,container='u16be compressed length + payload',compressed_bytes=len(data)-2,stored_bytes=len(data),compressed_sha256=hashlib.sha256(data).hexdigest(),uncompressed_bytes=len(pixels_out),tag=tag,record=number,source=source.name,disk=name,source_y=48,lines=144,sha256=hashlib.sha256(pixels_out).hexdigest()))
 assert len(image_records)==len(entries)
 if a.display in ('wobble-viewer','wobble-console'):pictures.append(('WOBBLE.DAT',1,0,b''.join(wobble_frames)))
 if a.display=='wobble-console':
  title=title[48*32:]
  pictures.append(('TITLE.DAT',2,0,loadm(title,0x0fe0)) if a.narration else ('TITLE.DAT',1,0,title))
 return pictures, image_records

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument("--music",action="store_true");p.add_argument("--ebdt-music",type=Path,help="EBDT checkout for the in-game soundtrack");p.add_argument('--compression',choices=['rle','deflate']);p.add_argument('--display',choices=['mixed','wobble','wobble-viewer','wobble-console'],default='mixed');p.add_argument('--source',type=Path,default=ROOT/'tiny_adventure');p.add_argument('--images',type=Path,default=Path('/mnt/c/Users/mqueiroz/OneDrive - NVIDIA Corporation/Área de Trabalho/rust-tiny-adventure/SG24'));p.add_argument('--wobble-assets',type=Path,default=ROOT/'tiny_adventure/assets');p.add_argument('--output',type=Path,default=ROOT/'build/tiny-adventure-release');p.add_argument('--sysroot',type=Path,default=ROOT/'build/std-tiny-adventure4-min/sysroot');p.add_argument('--fast-music',action='store_true');p.add_argument('--midi',type=Path);p.add_argument('--omit-story-csv',action='store_true');p.add_argument('--narration',type=Path);p.add_argument('--ffmpeg',default=shutil.which('ffmpeg'));a=p.parse_args();
 if a.omit_story_csv and not a.ebdt_music:p.error('--omit-story-csv requires the packed story build (--ebdt-music)')
 if a.midi and not a.ebdt_music:p.error('--midi requires --ebdt-music')
 if a.fast_music and not a.ebdt_music:p.error('--fast-music requires --ebdt-music')
 if a.narration and (not a.ebdt_music or not a.ffmpeg):p.error('--narration requires --ebdt-music and FFmpeg')
 if a.music and a.ebdt_music:p.error('select either --music or --ebdt-music')
 music_enabled=bool(a.music or a.ebdt_music)
 if music_enabled and a.display!='wobble-console':p.error('music requires --display wobble-console')
 if a.display in ('wobble-viewer','wobble-console'):
  if a.compression:p.error('--compression is not used by raw Wobblemode assets')
 else:a.compression=a.compression or('deflate'if a.display=='wobble'else'rle')
 up=a.source.resolve()
 port=ROOT/'ports/tiny-adventure'
 if not (up/'story.csv').is_file():
  p.error(f"missing story.csv in {up}")
 english=list(csv.reader((up/'story.csv').open(encoding='utf-8'),delimiter=';'))
 portuguese=list(csv.reader((port/'story.pt-BR.csv').open(encoding='utf-8'),delimiter=';'))
 assert len(english)==len(portuguese),'translation record count differs'
 for en,pt in zip(english,portuguese):
  assert len(en)==len(pt)==4 and [en[i]for i in [0,1,3]]==[pt[i]for i in [0,1,3]],'translation changed types, tags or health'
  pt[2].encode('latin1')
 story_bytes=((up/'story.csv').read_bytes(),(port/'story.pt-BR.csv').read_bytes())
 try:
  index_source,story_indexes=rust_index(*story_bytes)
  if a.display == "wobble-console":
   validate_vault(story_indexes[0])
  pictures, image_records = prepare_pictures(a, story_indexes[0])
 except ValueError as error:
  p.error(str(error))
 out=a.output.resolve()
 out.mkdir(parents=True,exist_ok=False)
 project=out/'source'
 (project/'src').mkdir(parents=True)
 (project/'csv_probe/src').mkdir(parents=True)
 game_source='viewer.rs'if a.display=='wobble-viewer'else('game_wobble_console.rs'if a.display=='wobble-console'else('game_wobble.rs'if a.display=='wobble'else'game.rs'))
 for src,dst in [('Cargo.toml','Cargo.toml'),('Cargo.lock','Cargo.lock'),(game_source,'src/main.rs'),('Cargo.probe.toml','csv_probe/Cargo.toml'),('Cargo.probe.lock','csv_probe/Cargo.lock'),('csv_probe.rs','csv_probe/src/main.rs')]:shutil.copyfile(port/src,project/dst)
 manifest=project/'Cargo.toml';manifest.write_text(manifest.read_text().replace('../../crates/',str(ROOT/'crates')+'/'))
 shutil.copyfile(port/'build.rs',project/'build.rs')
 shutil.copyfile(port/'raster.S',project/'src/raster.S')
 shutil.copyfile(port/'wobble.S',project/'src/wobble.S')
 shutil.copyfile(port/'wobble_viewer.S',project/'src/wobble_viewer.S')
 shutil.copyfile(port/'wobble_console.S',project/'src/wobble_console.S')
 score_frames=None
 if music_enabled:
  shutil.copyfile(port/'music_ebdt.inc',project/'src/music_ebdt.inc')
  score=compile_ebdt_score(a.ebdt_music.resolve(),fast=a.fast_music,midi_path=a.midi) if a.ebdt_music else compile_score(port/'music/mountain-king.vt2')
  if a.ebdt_music:score_frames=int(score.splitlines()[0].rsplit(maxsplit=1)[1])
  (project/'src/music_score.inc').write_text(score)
  shutil.copyfile(port/'music_full.inc',project/'src/music_full.inc')
 shutil.copyfile(port/'inflate.c',project/'src/inflate.c')
 shutil.copyfile(port/'inflate.S',project/'src/inflate.S')
 shutil.copyfile(port/'rle.S',project/'src/rle.S')
 (project/'story.csv').write_bytes(story_bytes[0])
 (project/'story.pt-BR.csv').write_bytes(story_bytes[1])
 if a.ebdt_music:
  packed,packed_index=pack_story(story_bytes,story_indexes)
  (project/'src/packed_index.rs').write_text(packed_index)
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
 for name,manifest in [('game',project/'Cargo.toml'),('probe',project/'csv_probe/Cargo.toml')]:
  features=[feature for feature,enabled in [('deflate',a.compression=='deflate'),('wobble',a.display=='wobble'),('wobble-viewer',a.display=='wobble-viewer'),('wobble-console',a.display=='wobble-console'),('music',music_enabled),('music-full',bool(a.ebdt_music)),('opening-voice',bool(a.narration)),('music-fast',a.fast_music)]if enabled]
  run([sys.executable,'tools/cargo_std.py','--manifest-path',manifest,'--release','--sysroot',sysroot,'--output',out/name,*(['--console-buffer']if name!='probe'else[]),*(('--features',','.join(features))if name=='game'and features else[])],out/(name+'-build.log'))
 stories=[('STORY.CSV',1,0,(project/'story.csv').read_bytes()),('STORYPT.CSV',1,0,(project/'story.pt-BR.csv').read_bytes())]
 if a.omit_story_csv:stories=[]
 if a.ebdt_music:
  pictures.append(('SCENES.DAT',1,0,packed))
 disk=out/'game/test.dsk';files=read_files(disk.read_bytes())
 opening=None
 if a.narration:
  audio,opening=narration(a.narration.resolve(),a.ffmpeg,out,port)
  pictures.append(('VOICE.BIN',2,0,audio))
  basic=files['TEST.BAS']['data']
  assert basic.startswith(b'10 PCLEAR 7\r')
  files['TEST.BAS']['data']=(b'10 PCLEAR 5\r12 CLEAR 200,&H33FF\r'
    b'14 LOADM "TITLE.DAT":LOADM "VOICE.BIN":EXEC &H3400\r16 CLEAR 200,&H3EFF:PCLEAR 7\r'+basic.split(b'\r',1)[1])
 if a.display=='wobble-viewer':
  basic=files['TEST.BAS']['data']
  assert basic.count(b'10 PCLEAR 7\r')==1 and basic.count(b'20 CLEAR 200,&H3EFF\r')==1,'unexpected Disk BASIC launcher'
  files['TEST.BAS']['data']=basic.replace(b'10 PCLEAR 7\r',b'10 PCLEAR 1\r').replace(b'20 CLEAR 200,&H3EFF\r',b'20 CLEAR 200,&H23DF\r')
 boot=None
 name='test.dsk'
 packaged_files=files
 if a.ebdt_music:
  name='goblin.dsk'
  basic=files['TEST.BAS']['data']
  before,after=basic.split(b'\r130 ',1)
  files['TEST.BAS']['data']=before+b'\r125 IF PEEK(&H2829)=2 THEN DRIVE 0:DOS\r130 '+after
  packaged_files={'GOBLIN.BAS' if n=='TEST.BAS' else n:f for n,f in files.items()}
  boot_file=out/'goblin-boot.bin'
  run([ROOT/'.sources/lwtools/lwasm/lwasm','--6809','--format=raw',f'--output={boot_file}',port/'goblin_boot.asm'],out/'boot-build.log')
  boot=boot_file.read_bytes()
 game_disk=out/name
 image=disk_image([(n,f['type'],f['ascii'],f['data'])for n,f in packaged_files.items()]+stories+pictures,boot_track=boot)
 disk.write_bytes(image)
 game_disk.write_bytes(image)
 (out/'images.json').write_text(json.dumps(image_records,indent=2)+'\n')
 decoded=read_files(image)
 for name,_,_,data in pictures:assert decoded[name]['data']==data
 report=dict(status='BUILT',narration=opening,music='In the Hall of the Mountain King' if a.music or a.midi else 'Em Busca dos Tesouros' if a.ebdt_music else None,music_frames=score_frames,midi_sha256=sha(a.midi) if a.midi else None,waveform='bowed string' if a.midi else 'triangle' if a.ebdt_music else None,pcm_percussion=bool(a.ebdt_music and not a.midi),source_repository='https://github.com/emicastro/tiny_adventure',story_sha256=sha(up/'story.csv'),portuguese_story_sha256=sha(port/'story.pt-BR.csv'),languages=['pt-BR','en'],csv_version='1.4.0',serde_core_version='1.0.230',heap_bytes=4096,csv_buffer_bytes=256,display='full-frame Wobblemode 256x192; no console overlay'if a.display=='wobble-viewer'else('144-line Wobblemode crop (source rows 48-191) + 48-line PMODE4 40-column console footer'if a.display=='wobble-console'else('144-line SG24/Wobble image area + 48-line PMODE4 40-column console footer'if a.display=='wobble'else'144 SG24 lines + 48 PMODE4/40 lines')),images=image_records,keyboard='CoCo PIA matrix scan; immediate choices, arrows and paged scrolling',colors=('Wobblemode upper scene with PMODE4 40-column green-on-dark-green console (CSS0)'if a.display in ('wobble-viewer','wobble-console')else'SG24 scene with PMODE4 40-column green-on-dark-green console (CSS0)'),storage='packed bilingual SCENES.DAT; cropped Wobblemode scenes and a separate title'if a.ebdt_music else 'indexed external CSV; raw full-frame Wobblemode images'if a.display=='wobble-viewer'else 'indexed external CSV; cropped Wobblemode scenes and a separate title'if a.display=='wobble-console'else'indexed external CSV via std::io::Seek and Read::read_exact; compressed 144-line SG24 images',story_index=story_indexes,story_index_source_sha256=sha(project/'src/story_index.rs'),compression=dict(format='raw-wobblemode'if a.display in ('wobble-viewer','wobble-console')else a.compression,container_header_bytes=0 if a.display in ('wobble-viewer','wobble-console')else 2,raw_bytes=(6144 if a.display=='wobble-viewer'else 4608)*len(image_records),compressed_bytes=sum(r['compressed_bytes']for r in image_records),stored_bytes=sum(r['stored_bytes']for r in image_records)),image_staging_static_bytes=6144 if a.display=='wobble-viewer'else(2816 if a.display=='wobble-console'else(RLE_HEAD if a.compression=='rle'else DEFLATE_HEAD)),image_staging_heap_bytes=0 if a.display in ('wobble-viewer','wobble-console')else max(max(0,r['compressed_bytes']-(RLE_HEAD if a.compression=='rle'else DEFLATE_HEAD))for r in image_records),image_staging_reserved_console_bytes=1792 if a.display=='wobble-console'else 0,basic_string_top=0x23df if a.display=='wobble-viewer'else 0x3eff,transition='fill hidden 6144-byte buffer; switch SAM base at next Wobblemode field sync'if a.display=='wobble-viewer'else('hold the last scene and Loading... during staged disk reads'if a.display=='wobble-console'else'hold raster during disk I/O; resume Wobble upper region and PMODE4 footer after scene commit'),raster_sync='EBDT Wobblemode split between SAM mode 2 and mode 6 at HS 70/71, alternating per field'if a.display=='wobble-viewer'else('Wobblemode V2 phase alternates at HS 70/71; only VDG mode changes in the footer'if a.display=='wobble-console'else'V1=1/V2=0 at FS; V2=1 at HS 114/115; V1=V2=0 before PMODE4 scanlines 144-191'),borders='black on all four sides; dark-green PMODE4 console background',redraw_background='black native SG4 at 0x0400; BASIC spaces restored on exit',optimization='Oz + fat LTO (libm O2)',panic='status 101, no formatted diagnostics',game_disk_sha256=sha(game_disk),probe_disk_sha256=sha(out/'probe/test.dsk'),source_sha256={str(f.relative_to(port)):sha(f)for f in port.iterdir()if f.is_file()});(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(game_disk)
if __name__=='__main__':main()
