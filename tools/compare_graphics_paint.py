#!/usr/bin/env python3
"""Compare a preserved Rust-run demo with a native-run demo using identical masks.

The reference package must export demo_render_page with the same PaintJob ABI.
This compares compressed run decoding, not arbitrary dynamic console text.
"""
import argparse,hashlib,json,os
from pathlib import Path
from coco import CoCo
from smoke import symbols
from std_disk_gate import prepare,release
from hdbdos import ide_image,firmware
from bench_measure import monitor,ticks,delta_cycles
from test_graphics_tour import expected,native_pixels,GEOMETRY
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__)
 for argument in ['reference','build','checks','output']:p.add_argument('--'+argument,type=Path,required=True)
 a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 old=json.loads((a.reference/'manifest.json').read_text());new=json.loads((a.build/'manifest.json').read_text());checks=json.loads((a.checks/'summary.json').read_text());records=[]
 os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');rom=firmware(out/'firmware')
 (out/'reference.img').write_bytes(ide_image({0:prepare((a.reference/'demo.dsk').read_bytes())},count=1))
 with CoCo(out/'reference.img',out/'xroar.log','hdbdos',pseudo_regs=True,firmware_rom=rom)as machine:
  r=machine.remote;r.sock.settimeout(90);release(r)
  for index,record in enumerate(old['modes']):
   labels=symbols(Path(record['package'])/'program.map');pages=checks['checks'][index]['pages'];measured=next((v for v in pages if not v.get('row_colors')),pages[0]);page=json.loads((Path(new['modes'][index]['package'])/'fonts.json').read_text())['pages'][measured['page']]
   assert not measured.get('row_colors'),'Reference cannot compare scanline recoloring'
   fg,bg=measured['foreground'],measured['background']
   r.until(labels['coco_main']);entry=r.registers();ret=int.from_bytes(r.read(entry['s'],2),'big')
   r.until(labels['demo_render_page']);registers=r.registers();packet=bytearray(r.read(registers['x'],11));runs=bytes(page['runs']);assert len(runs)<=0x1000
   # Scratch lies in PCLEAR-reserved, unused canvas memory, away from S and code.

   for offset in range(0,len(runs),128):r.write(0x2800+offset,runs[offset:offset+128])
   packet[4:8]=b'\x28\x00'+len(runs).to_bytes(2,'big');packet[8:11]=bytes([fg,bg,0]);r.write(registers['x'],packet)
   end=int.from_bytes(r.read(registers['s'],2),'big');start=ticks(r);r.until(end);cycles=delta_cycles(start,ticks(r));assert r.registers()['x']==0
   w,h,kind=GEOMETRY[index];image=r.read(0xe00,int.from_bytes(packet[2:4],'big'));assert native_pixels(image,w,h,kind)==expected(index,page,fg,bg)
   assert image==b''.join(bytes([(mask&fg)|(~mask&bg)])*count for count,mask in zip(runs[::2],runs[1::2]))
   r.until(labels['coco_basic_poll']);monitor(r,'input reset');scanret=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(scanret)
   r.until(labels['coco_basic_poll']);monitor(r,f'input key {27 if index==8 else 65+index} 1');r.until(ret);monitor(r,'input reset')
   row=dict(mode=record['mode'],reference_cycles=cycles,native_cycles=measured['cycles'],speedup=round(cycles/measured['cycles'],3),identical_output=True,reference_sha256=record['sha256'],native_sha256=new['modes'][index]['sha256']);records.append(row);print(row,flush=True)
 report=dict(status='PASS',scope='Identical native masks, framebuffer length and color bytes. Preserved Rust run-decoder with six-byte U fills versus validated native run-decoder with four-byte U fills. Full-frame paint includes firmware IRQ time. SG24 uses a solid-background frame, excluding scanline recoloring. This does not measure arbitrary dynamic text or compare the different layouts of the original scrolling demo.',records=records)
 (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
