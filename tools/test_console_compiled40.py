#!/usr/bin/env python3
"""PMODE 4/40 compiled-font integration: real all-RAM loader, input, styles and full pixel oracle."""
import argparse,json,os,hashlib,shutil
from pathlib import Path
from coco import CoCo
from smoke import symbols
from bench_measure import monitor,ticks,delta_cycles
from console_window_oracle import View,geometry,expected
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',required=True,type=Path);p.add_argument('--output',required=True,type=Path);p.add_argument('--storage',choices=['decb','hdbdos-floppy'],default='decb');p.add_argument('--publish',action='store_true');a=p.parse_args();build=a.build.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);labels=symbols(build/'program.map');font=next((build/'cargo').glob('**/font-6.bin')).read_bytes();view=View(geometry('pmode4',6,40));phase=0;rows=[]
 os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');rom=None
 if a.storage=='hdbdos-floppy':
  from hdbdos import firmware
  rom=firmware(out/'firmware',base=0xff70)
 with CoCo(build/'test.dsk',out/'xroar.log',a.storage,pseudo_regs=True,firmware_rom=rom)as machine:
  r=machine.remote;r.sock.settimeout(30);r.until(labels['coco_main']);entry=r.registers();ret=int.from_bytes(r.read(entry['s'],2),'big');assert entry['sam']&0x8000
  first=int.from_bytes(r.read(0x19,2),'big');last=int.from_bytes(r.read(0x1b,2),'big');basic=r.read(first,last-first);irq=r.read(0x10c,3)
  compiled=next(v for k,v in labels.items()if k.startswith('console40_regular_')and k.endswith('_0_0'));hits=0
  def frame(event,probe=False):
   print('frame',event,flush=True)
   nonlocal hits
   r.until(labels['coco_viewer_begin']);clock=ticks(r)
   if probe:
    r.until(compiled);hits+=1
   r.until(labels['coco_viewer_end']);cycles=delta_cycles(clock,ticks(r));r.until(labels['coco_viewer_ready']);actual=r.read(0xe00,6144);want=expected('pmode4',6,40,view,phase,font)
   if actual!=want:
    (out/'actual.bin').write_bytes(actual);(out/'expected.bin').write_bytes(want);raise AssertionError((event,next((i,x,y)for i,(x,y)in enumerate(zip(actual,want))if x!=y)))
   assert r.registers()['sam']&0x8000;rows.append(dict(event=event,cycles=cycles));(out/'frame.bin').write_bytes(actual)
  def poll():r.until(labels['coco_basic_poll'])
  def key(value):
   print('key',value,flush=True)
   poll();monitor(r,'input reset')
   for _ in range(128):
    end=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(end);released=r.registers()['b']==0;poll()
    if released:break
   monitor(r,f'input key {value} 1')
   for _ in range(128):
    end=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(end)
    if r.registers()['b']==value:monitor(r,'input reset');return
    poll()
   raise AssertionError('real keyboard key not accepted')
  print('entry ready',flush=True)
  frame('initial',True)
  for value,event,update in [(ord('C'),'palette',lambda:None),(ord('L'),'pan-right',lambda:view.pan(4,0)),(ord('W'),'wrap',view.toggle),(ord('J'),'pan-down',lambda:view.pan(0,1))]:
   key(value)
   if value==ord('C'):phase=1
   update();frame(event)
  key(ord('Q'));r.until(ret);assert r.registers()['x']==0 and r.registers()['s']==entry['s']+2 and r.registers()['dp']==entry['dp'];assert r.read(first,last-first)==basic and r.read(0x10c,3)==irq
  assert r.command('Z2,3e10,1')=='OK';assert r.command('c')=='S05'and r.read(0x3e10,1)==b'B';assert not r.registers()['sam']&0x8000
 report=dict(status='PASS',storage=a.storage,compiled_routine_executed=hits>0,all_ram=True,returned_to_basic=True,complete_framebuffer_oracle=True,events=rows,disk_sha256=hashlib.sha256((build/'test.dsk').read_bytes()).hexdigest());(out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
 if a.publish:shutil.copyfile(build/'test.dsk',ROOT/'build/rust-coco-console-compiled40.dsk')
 print(out/'summary.json')
if __name__=='__main__':main()
