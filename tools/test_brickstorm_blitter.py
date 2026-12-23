#!/usr/bin/env python3
"""Verify/time actual Rust asm! blits in XRoar against a portable Rust oracle."""
import argparse,hashlib,json,os,statistics
from pathlib import Path
from coco import CoCo
from smoke import symbols
from std_disk_gate import prepare,release
from bench_measure import ticks,delta_cycles,monitor
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',type=Path,default=ROOT/'build/brickstorm-blitter-check/target');a=p.parse_args();build=a.build.resolve();out=build.parent;labels=symbols(build/'program.map');disk=out/'probe.dsk';disk.write_bytes(prepare((build/'test.dsk').read_bytes()));os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');samples=[]
 with CoCo(disk,out/'xroar.log',pseudo_regs=True)as m:
  r=m.remote;r.sock.settimeout(60);release(r);r.until(labels['std_banked_start']);r.until(labels['coco_main']);r.until(labels['brickstorm_clock']);assert r.read(labels['brickstorm_clock'],1)==b'\x39';t=ticks(r);r.command('s');assert delta_cycles(t,ticks(r))==5;assert r.registers()['sam']&0x1800==0
  begin=labels['brickstorm_bitmap_begin'];done=labels['brickstorm_blit_check_done'];r.breakpoint(begin);r.breakpoint(done)
  while True:
   signal=r.command('c');assert signal=='S05';pc=r.registers()['pc']
   if pc==done:break
   assert pc==begin;r.command(f'z0,{begin:x},1');data=r.read(0x4c72,10);start=ticks(r);r.until(labels['brickstorm_bitmap_end']);cycles=delta_cycles(start,ticks(r));samples.append(dict(width=int.from_bytes(data[:2],'big'),height=int.from_bytes(data[2:4],'big'),masked=bool(data[4]),backend='rust'if data[5]==0 else 'inline_asm',x=int.from_bytes(data[6:8],'big',signed=True),y=int.from_bytes(data[8:10],'big',signed=True),cycles=cycles));r.breakpoint(begin)
  assert r.read(0x4c70,1)==b'\1','native blits differ from Rust oracle or touched guards'
 assert len(samples)==796
 report=dict(status='PASS',cases=398,calibration='five-cycle RTS, fixed SAM slow, 16 event ticks per CPU cycle',coverage='398 opaque/masked clipping/stride cases, widths through 513, heights through 257; high-byte counters, guards and row padding compared',disk_sha256=hashlib.sha256((build/'test.dsk').read_bytes()).hexdigest(),samples=samples)
 (out/'blitter-check.json').write_text(json.dumps(report,indent=2)+'\n')
 for w,h in [(1,4),(8,13),(32,23)]:
  for masked in [False,True]:
   row=[s for s in samples if s['width']==w and s['height']==h and s['masked']==masked and s['x']==0 and s['y']==0];print(w,h,'masked'if masked else'opaque',[(s['backend'],s['cycles'])for s in row],flush=True)
 print('PASS: 398 target cases / 796 measured blits',flush=True)
if __name__=='__main__':main()
