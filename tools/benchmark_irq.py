#!/usr/bin/env python3
"""Compare byte-copy vs native word push/pull IRQ adapters during real VSYNC IRQ."""
import argparse,json,subprocess,sys
from pathlib import Path
from smoke import ROOT,symbols
from coco import CoCo,READY,MAILBOX
from bench_measure import ticks,delta_cycles


def main():
 parser=argparse.ArgumentParser(__doc__);parser.add_argument('--output',type=Path,default=ROOT/'build/irq-benchmark');args=parser.parse_args()
 out=args.output.resolve()
 if out.exists():parser.error('refusing to overwrite evidence')
 out.mkdir(parents=True);rows=[]
 for name,source in [('byte-copy','benchmarks/irq/reference.S'),('word-stack','runtime/irq.S')]:
  case=json.loads((ROOT/'tests/runtime_cases.json').read_text());case[0]['irq_adapter']=source
  manifest=out/(name+'.json');manifest.write_text(json.dumps(case,indent=2)+'\n')
  command=[sys.executable,str(ROOT/'tools/smoke.py'),'--manifest',str(manifest),'--case','runtime_irq','--target','rom','--reuse-rom','--results-dir',str(out/name)]
  with (out/(name+'.log')).open('w') as stream:subprocess.run(command,stdout=stream,stderr=subprocess.STDOUT,check=True)
  for opt in ['0','2']:
   folder=out/name/'rom/runtime_irq'/('O'+opt);labels=symbols(folder/'program.map')
   for repeat in range(3):
    with CoCo(folder/'test.rom',folder/f'measure-{repeat}.log','rom',pseudo_regs=True) as machine:
     r=machine.remote
     if int.from_bytes(r.read(MAILBOX,2),'big')!=READY:r.until(labels['inputs_ready'])
     r.write(MAILBOX+2,bytes.fromhex('0001000000000000'))
     r.until(labels['coco_irq_entry']);before=r.registers();frame=r.read(before['s'],12)
     if before['sam']&0x1800:raise RuntimeError('SAM is not slow mode')
     start=ticks(r);r.until(labels['coco_irq_return']);r.command('s');end=ticks(r);after=r.registers()
     if after['s']!=before['s']+12 or after['dp']!=frame[3] or after['pc']!=int.from_bytes(frame[10:12],'big'):raise RuntimeError('hardware frame restoration failed')
     r.until(labels['results_ready']);memory=r.read(MAILBOX,16)
     if memory[:2]!=b'\x60\x0d' or int.from_bytes(memory[12:16],'big')!=case[0]['vectors'][0]['expected']:raise RuntimeError('foreground completion/result mismatch')
     rows.append(dict(adapter=name,opt=opt,repeat=repeat,cycles=delta_cycles(start,end),frame=frame.hex(),before=before,after=after))
  print(name,'PASS',flush=True)
 for name in ['byte-copy','word-stack']:
  for opt in ['0','2']:
   values={r['cycles'] for r in rows if r['adapter']==name and r['opt']==opt}
   if len(values)!=1:raise RuntimeError('IRQ duration not repeatable')
 (out/'summary.json').write_text(json.dumps(dict(status='PASS',interval='IRQ handler entry through RTI, excludes hardware interrupt-entry stacking',cpu='6809 SAM slow',rows=rows),indent=2)+'\n')
if __name__=='__main__':main()
