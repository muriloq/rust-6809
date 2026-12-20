#!/usr/bin/env python3
"""Measure actual enqueue-to-ready scroll latency on the NTSC CoCo CPU clock."""
import argparse,hashlib,json,os,statistics
from pathlib import Path
from coco import CoCo
from smoke import symbols
from bench_measure import monitor,ticks,delta_cycles
from std_disk_gate import prepare,release
ROOT=Path(__file__).resolve().parents[1]
CPU_HZ=14318180/16

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--storage',choices=['decb','hdbdos-floppy','hdbdos'],default='decb');p.add_argument('--build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--baseline',type=Path);p.add_argument('--max-scroll-ms',type=float,default=100);a=p.parse_args();build=a.build.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);disk=(build/'test.dsk').read_bytes();(out/'test.dsk').write_bytes(prepare(disk));labels=symbols(build/'program.map');os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');events=[]
 artifact=out/'test.dsk';rom=None
 if a.storage!='decb':
  from hdbdos import firmware,ide_image
  rom=firmware(out/'firmware',base=0xff50 if a.storage=='hdbdos'else 0xff70)
  if a.storage=='hdbdos':
   artifact=out/'miniide.img';artifact.write_bytes(ide_image({0:(out/'test.dsk').read_bytes()}))
 with CoCo(artifact,out/'xroar.log',a.storage,pseudo_regs=True,firmware_rom=rom)as machine:
  r=machine.remote;r.sock.settimeout(90);release(r);r.until(labels['tiny_game_waiting'])
  def key(value,kind):
   monitor(r,'input reset');r.until(labels['tiny_raster_after_pmode']);r.until(labels['tiny_game_poll_key']);physical=91 if value==10 else value;monitor(r,f'input key {physical} 1');r.until(labels['tiny_emit_key']);assert r.registers()['a']==value;start=ticks(r);monitor(r,'input reset')
   csv_ms=None
   if kind=='load':
    r.until(labels['avntr_game::scene']);before_csv=ticks(r);return_pc=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(return_pc);csv_ms=1000*delta_cycles(before_csv,ticks(r))/CPU_HZ
   r.until(labels['tiny_game_waiting']);cycles=delta_cycles(start,ticks(r));event=dict(kind=kind,key=value,cycles=cycles,ms=1000*cycles/CPU_HZ,tag=r.read(0x2608,16).split(b'\0')[0].decode(),scroll=int.from_bytes(r.read(0x2618,2),'big'));
   if csv_ms is not None:event['csv_ms']=csv_ms
   events.append(event);print(event,flush=True)
  key(49,'load');assert events[-1]['tag']=='BEGINNING';key(48,'load');assert events[-1]['tag']=='ENTRY'
  for value in [32,8,10,94,32,8,10,94]:key(value,'scroll')
 values=[e['ms']for e in events if e['kind']=='scroll'];assert max(values)<=a.max_scroll_ms,('scroll latency regression',max(values))
 report=dict(status='PASS',storage=a.storage,cpu_hz=CPU_HZ,timing='physical IRQ enqueue to next input-ready; scanning adds up to one 60 Hz field',scroll_min_ms=min(values),scroll_max_ms=max(values),scroll_mean_ms=statistics.mean(values),disk_sha256=hashlib.sha256(disk).hexdigest(),events=events)
 if a.baseline:
  baseline=json.loads(a.baseline.read_text());old=baseline if isinstance(baseline,list)else baseline['events'];old=[e['ms']for e in old if e.get('kind')=='scroll']or[e['ms']for e in old[2:]];report.update(baseline_mean_ms=statistics.mean(old),mean_speedup=statistics.mean(old)/statistics.mean(values))
 (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');print(out/'summary.json')
if __name__=='__main__':main()
