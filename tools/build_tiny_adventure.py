#!/usr/bin/env python3
"""Build Tiny Adventure and a full-csv compatibility probe with reproducible 16-bit adaptations."""
import argparse,hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
from ebdt_disk import disk_image,read_files
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(argv,log):
 with log.open('w')as out:subprocess.run([str(x)for x in argv],cwd=ROOT,stdout=out,stderr=subprocess.STDOUT,check=True)
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--source',type=Path,default=ROOT/'tiny_adventure');p.add_argument('--output',type=Path,default=ROOT/'build/tiny-adventure-release');p.add_argument('--sysroot',type=Path,default=ROOT/'build/std-tiny-adventure8/sysroot');a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);up=a.source.resolve();assert(up/'story.csv').is_file(),'clone https://github.com/emicastro/tiny_adventure first'
 port=ROOT/'ports/tiny-adventure';project=out/'source';(project/'src').mkdir(parents=True);(project/'csv_probe/src').mkdir(parents=True)
 for src,dst in [('Cargo.toml','Cargo.toml'),('Cargo.lock','Cargo.lock'),('game.rs','src/main.rs'),('Cargo.probe.toml','csv_probe/Cargo.toml'),('Cargo.probe.lock','csv_probe/Cargo.lock'),('csv_probe.rs','csv_probe/src/main.rs')]:shutil.copyfile(port/src,project/dst)
 shutil.copyfile(up/'story.csv',project/'story.csv')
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
 if not meta.exists():run([sys.executable,'tools/build_std.py','--heap-bytes','8192','--output',sysroot.parent],out/'std-build.log')
 config=json.loads(meta.read_text());assert config['heap_bytes']==8192 and config['banked'],'requires 8 KiB heap all-RAM std sysroot'
 for name,manifest in [('game',project/'Cargo.toml'),('probe',project/'csv_probe/Cargo.toml')]:run([sys.executable,'tools/cargo_std.py','--manifest-path',manifest,'--release','--sysroot',sysroot,'--output',out/name],out/(name+'-build.log'))
 files=read_files((out/'game/test.dsk').read_bytes());image=disk_image([(n,f['type'],f['ascii'],f['data'])for n,f in files.items()]+[('STORY.CSV',1,0,(project/'story.csv').read_bytes())]);(out/'game/test.dsk').write_bytes(image);assert read_files(image)['STORY.CSV']['data']==(up/'story.csv').read_bytes()
 report=dict(status='BUILT',source_repository='https://github.com/emicastro/tiny_adventure',story_sha256=sha(up/'story.csv'),csv_version='1.4.0',serde_core_version='1.0.230',heap_bytes=8192,csv_buffer_bytes=256,storage='one scene at a time, external STORY.CSV',optimization='Oz + fat LTO',game_disk_sha256=sha(out/'game/test.dsk'),probe_disk_sha256=sha(out/'probe/test.dsk'),source_sha256={str(f.relative_to(port)):sha(f)for f in port.iterdir()if f.is_file()});(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(out/'game/test.dsk')
if __name__=='__main__':main()
