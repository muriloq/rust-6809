#!/usr/bin/env python3
"""Verify the dynamic compiled-font demo's pixels, generated calls and keyboard."""
import argparse,json,os,hashlib,shutil
from pathlib import Path
from coco import CoCo
from smoke import symbols
from std_disk_gate import prepare,release
from bench_measure import monitor
from test_compiled_fonts import source,oracle
from ebdt_disk import read_files,disk_image
from font_notices import disk_files,provenance
from hdbdos import ide_image,firmware
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--storage',choices=['decb','ide'],default='decb');p.add_argument('--publish',action='store_true');a=p.parse_args();build=a.build.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 files=read_files((build/'test.dsk').read_bytes());disk=disk_image([(n,f['type'],f['ascii'],f['data'])for n,f in files.items()]+[('DEMO.BAS',0,255,b'10 RUN "TEST"\r')]+disk_files());(build/'demo.dsk').write_bytes(disk);(build/'demo.img').write_bytes(ide_image({0:disk},count=1))
 expected=b'\xff'*6144
 for name,y,text in [('micro',60,b'HELLO CRUSTACEOS!'),('tiny',92,b'Hello Crust\xe1ceos!'),('large',124,b'Hello Crust\xe1ceos!')]:
  src=source(build,name)
  for i,code in enumerate(text):expected=oracle(expected,'pmode4',src,code,64+i*8,y,1,1,0,255)
 os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');labels=symbols(build/'program.map');image=prepare(disk)
 if a.storage=='ide':artifact=out/'test.img';artifact.write_bytes(ide_image({0:image},count=1));rom=firmware(out/'firmware')
 else:artifact=out/'test.dsk';artifact.write_bytes(image);rom=None
 with CoCo(artifact,out/'xroar.log','hdbdos'if a.storage=='ide'else'decb',pseudo_regs=True,firmware_rom=rom)as machine:
  r=machine.remote;r.sock.settimeout(90);release(r);r.until(labels['coco_main']);entry=r.registers();ret=int.from_bytes(r.read(entry['s'],2),'big')
  r.write(0x2600,b'\xa5'*16);r.until(labels['micro_48_0_0']);r.until(labels['tiny_48_0_0']);r.until(labels['large_48_0_0']);r.until(labels['coco_basic_poll']);assert r.read(0xe00,6144)==expected;assert r.read(0x2600,16)==b'\xa5'*16
  monitor(r,'input reset');end=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(end);r.until(labels['coco_basic_poll']);monitor(r,'input key 67 1');end=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(end);monitor(r,'input reset');r.until(labels['coco_basic_poll']);assert r.read(0xe00,6144)==bytes(v^255 for v in expected)
  end=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(end);r.until(labels['coco_basic_poll']);monitor(r,'input key 27 1');r.until(ret);assert r.registers()['s']==entry['s']+2;assert r.registers()['dp']==entry['dp'];monitor(r,'input reset')
 from render_graphics_tour import png
 rows=[b''.join(bytes((0,200,50)if expected[y*32+x//8]&(128>>(x%8))else(0,0,0))for x in range(256))for y in range(192)];png(out/'preview.png',rows)
 report=dict(status='PASS',storage=a.storage,per_character_native_calls=True,colors_key=True,returned_to_basic=True,binary_bytes=(build/'test.bin').stat().st_size,disk_sha256=hashlib.sha256(disk).hexdigest(),font_sources=provenance())
 (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
 if a.publish:
  for src,dst in [('demo.dsk','rust-coco-compiled-fonts.dsk'),('demo.img','rust-coco-compiled-fonts.img')]:shutil.copyfile(build/src,ROOT/'build'/dst)
 print('PASS:',a.storage,report['binary_bytes'],'bytes; real per-character ASM, colors and BASIC return')
if __name__=='__main__':main()
