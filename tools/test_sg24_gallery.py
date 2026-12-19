#!/usr/bin/env python3
"""Verify all converted SG24 pictures by loading the actual gallery disk in XRoar."""
import argparse,hashlib,json,os
from pathlib import Path
from coco import CoCo
from bench_measure import monitor
from std_disk_gate import prepare,release
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--assets',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--storage',choices=['decb','hdbdos-floppy'],default='decb');a=p.parse_args();assets=a.assets.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);disk=(assets/'sg24-gallery.dsk').read_bytes();(out/'test.dsk').write_bytes(prepare(disk));meta=json.loads((assets/'manifest.json').read_text());os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');rom=None
 if a.storage=='hdbdos-floppy':
  from hdbdos import firmware
  rom=firmware(out/'firmware',base=0xff70)
 with CoCo(out/'test.dsk',out/'xroar.log',a.storage,pseudo_regs=True,firmware_rom=rom)as m:
  r=m.remote;r.sock.settimeout(90);release(r);assert r.command('Z2,2606,1')=='OK';vector=int.from_bytes(r.read(0xa000,2),'big');events=[]
  def frame(index):
   assert r.command('c')=='S05';assert r.read(0x2606,1)==bytes([index]);regs=r.registers()
   if index:
    assert regs['sam']&7==6 and(regs['sam']>>3)&127==7;assert r.read(0xff22,1)[0]&0xf8==0
    actual=r.read(0xe00,6144);expected=(assets/meta['images'][index-1]['raw']).read_bytes();assert actual==expected,('gallery byte mismatch',index);(out/'frame.bin').write_bytes(actual)
   else:assert regs['sam']&7==0 and(regs['sam']>>3)&127==2
   events.append(index);print('picture',index,'PASS',flush=True)
  def key(value):
   r.until(vector);monitor(r,'input reset')
   for _ in range(128):
    end=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(end);neutral=r.registers()['a']==0;r.until(vector)
    if neutral:break
   monitor(r,f'input key {value} 1')
   for _ in range(128):
    end=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(end)
    if r.registers()['a']==value:monitor(r,'input reset');return
    r.until(vector)
   raise AssertionError(('gallery physical key not accepted',value))
  frame(1)
  for index in range(2,len(meta['images'])+1):key(32);frame(index)
  key(32);frame(1);key(8);frame(len(meta['images']));key(ord('Q'));frame(0)
 report=dict(status='PASS',pictures=len(meta['images']),every_framebuffer_verified=True,physical_keyboard=True,wrap=True,previous=True,returned_to_basic=True,storage=a.storage,events=events,disk_sha256=hashlib.sha256(disk).hexdigest());(out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');print(out/'summary.json')
if __name__=='__main__':main()
