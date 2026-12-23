#!/usr/bin/env python3
"""Profile the full instrumented Brickstorm application, not isolated kernels.
Build with --features benchmark into build/brickstorm-profile/target first.
"""
import argparse, bisect, collections, hashlib, json, os, re, statistics
from pathlib import Path
from coco import CoCo
from smoke import symbols
from std_disk_gate import prepare, release
from bench_measure import ticks, delta_cycles, monitor, MASTER_HZ
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'build/brickstorm-profile'
CASES=[(1,'ready'),(2,'free_flight'),(3,'brick_contacts'),(4,'paddle_contacts'),(5,'three_balls_four_drops_resize'),(6,'stress_plus_newest_note'),(7,'gate_opening')]
def main():
 global OUT
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,default=OUT);p.add_argument('--build',type=Path);p.add_argument('--case',action='append',choices=[name for _,name in CASES]);args=p.parse_args();OUT=args.output.resolve()
 OUT.mkdir(parents=True,exist_ok=True);target=args.build.resolve()if args.build else OUT/'target';disk=OUT/'probe.dsk';disk.write_bytes(prepare((target/'test.dsk').read_bytes()))
 os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');labels=symbols(target/'program.map');rows=[]
 if 'brickstorm_blit_check_done'in labels:raise ValueError('Use tools/test_brickstorm_blitter.py for standalone blitter-check builds')
 assert len({labels['brickstorm_'+name]for name in ['frame','simulated','audio_done','drawn','clock']})==5,'timing markers were merged'
 ranges=[]
 for line in (target/'program.map').read_text().splitlines():
  m=re.match(r'^\s*([0-9a-f]+)\s+[0-9a-f]+\s+([0-9a-f]+)\s+\d+\s{10,}(\S.*)$',line)
  if m and ':(' not in m[3] and '=' not in m[3] and not m[3].startswith('.'):ranges.append((int(m[1],16),int(m[2],16),m[3]))
 ranges.sort();addresses=[r[0]for r in ranges]
 for command,name in CASES:
  if args.case and name not in args.case:continue
  log=OUT/(name+'.log')
  with CoCo(disk,log,pseudo_regs=True)as machine:
   r=machine.remote;r.sock.settimeout(60);release(r);r.until(labels['std_banked_start']);r.until(labels['coco_main']);entry=r.registers();ret=int.from_bytes(r.read(entry['s'],2),'big');
   r.until(labels['brickstorm_clock']);monitor(r,'input reset')
   assert r.registers()['sam']&0x1800==0,'SAM is not fixed slow mode'
   assert r.read(labels['brickstorm_clock'],1)==b'\x39','calibration marker must be RTS'
   t=ticks(r);r.command('s');assert delta_cycles(t,ticks(r))==5,'RTS calibration failed'
   r.write(0x4c80,bytes([command,255 if command==6 else 0,1 if command in (4,5,6)else 0]))
   r.until(labels['brickstorm_frame']) # fixture setup outside timed interval
   initial_sp=r.registers()['s'];samples=[]
   for frame in range(10):
    trace=frame==3 and command in (2,6)
    if trace:monitor(r,'trace 1')
    a=ticks(r);r.until(labels['brickstorm_simulated']);b=ticks(r);state=r.read(0x4c90,4);pcm=None
    if state[2]!=0 or command==6:
     r.until(labels['brickstorm_pcm_play']);sp=r.registers()['s'];pcm_return=int.from_bytes(r.read(sp,2),'big');pcm_start=ticks(r);r.until(pcm_return);pcm=delta_cycles(pcm_start,ticks(r));assert pcm<=MASTER_HZ/16*.012,'PCM playback exceeded 12 ms'
    r.until(labels['brickstorm_audio_done']);c=ticks(r);r.until(labels['brickstorm_drawn']);d=ticks(r);restored=int.from_bytes(r.read(0x4c94,2),'big')
    if trace:monitor(r,'trace 0')
    r.until(labels['brickstorm_frame']);e=ticks(r)
    item={'frame':frame,'simulation':delta_cycles(a,b),'audio':delta_cycles(b,c),'render':delta_cycles(c,d),'sync_and_loop':delta_cycles(d,e),'total':delta_cycles(a,e),'balls':state[0],'drops':state[1],'collision_notes':state[2],'paddle_width':state[3],'restored_bytes':restored,'pcm_playback_cycles':pcm}
    samples.append(item)
   r.write(0x4c81,b'\0\0');monitor(r,'input key 81 1');r.until(ret);assert r.registers()['x']==0
  counts=collections.Counter();minimum_sp=initial_sp;instructions=0
  for line in log.read_text().splitlines():
   m=re.match(r'^([0-9a-f]{4})\|.*?\bs=([0-9a-f]{4})\b',line,re.I)
   if not m:continue
   pc=int(m[1],16);minimum_sp=min(minimum_sp,int(m[2],16));instructions+=1;i=bisect.bisect_right(addresses,pc)-1
   symbol=ranges[i][2]if i>=0 and (ranges[i][1]==0 or pc<ranges[i][0]+ranges[i][1])else f'unknown_{pc:04x}'
   counts[symbol]+=1
  if command in (5,6):
   assert all(s['balls']==3 and s['drops']==4 for s in samples),'stress objects were lost during sampling'
   assert samples[-1]['paddle_width']>samples[0]['paddle_width'],'resize fixture did not animate'
  assert all(s['total']==s['simulation']+s['audio']+s['render']+s['sync_and_loop']for s in samples)
  measured=samples[2:]
  summary={k:{'median':statistics.median(s[k]for s in measured),'max':max(s[k]for s in measured)}for k in ['simulation','audio','render','sync_and_loop','total','restored_bytes']}
  row={'name':name,'summary':summary,'samples':samples,'basic_return':'PASS','trace':{'instructions':instructions,'minimum_sp':hex(minimum_sp)if instructions else None,'stack_bytes_below_frame_entry':initial_sp-minimum_sp if instructions else None,'hotspots_by_instruction_count':counts.most_common(12)}};rows.append(row)
  print(name,summary,flush=True)
  report={'cpu':'6809, NTSC CoCo 1/2, SAM fixed slow','cpu_hz':MASTER_HZ/16,'calibration':'RTS = 5 CPU cycles; 16 event ticks per CPU cycle','budget_30hz':MASTER_HZ/16/30,'audio_policy':'monophonic newest impact; forced fixture selects note 8 instead of mixing eight pitches','instrumentation':'benchmark feature; fixture setup excluded; simulation/render telemetry and marker calls included; trace counts are instructions, not cycle attribution','samples':'10 consecutive frames per fixture, first 2 retained as cold transitions and excluded from steady summaries','native_blitter_check':'PASS (320 masked/opaque size/stride/clipping cases)'if 'brickstorm_blit_check_done'in labels else 'not enabled','binary_bytes':(target/'test.bin').stat().st_size,'disk_sha256':hashlib.sha256((target/'test.dsk').read_bytes()).hexdigest(),'cases':rows}
  (OUT/'benchmark.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
