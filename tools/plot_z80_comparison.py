#!/usr/bin/env python3
"""Export same-workload 6809/Z80 timing scenarios; preserve compiler/clock distinctions."""
import argparse,csv,hashlib,json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from plot_benchmarks import WORKLOADS
from bench_measure import MASTER_HZ
from smoke import ROOT


def main():
 p=argparse.ArgumentParser(__doc__)
 p.add_argument('--z80',type=Path,default=ROOT/'benchmarks/results/2026-12-13-z80.csv')
 p.add_argument('--m6809',type=Path,default=ROOT/'benchmarks/results/2026-12-13.csv')
 p.add_argument('--z80-hz',type=float,default=3250000)
 p.add_argument('--output',type=Path,default=ROOT/'benchmarks/charts/z80-comparison')
 args=p.parse_args()
 if args.z80_hz<=0:p.error('clock must be positive')
 out=args.output;out.mkdir(parents=True,exist_ok=True)
 m=list(csv.DictReader(args.m6809.open()));z=list(csv.DictReader(args.z80.open()));labels=[];data=[[],[],[],[]]
 for kernel,inputs,label in WORKLOADS:
  labels.append(label)
  for i,compiler in enumerate(['rust','llvm-c','cmoc']):
   row=next(r for r in m if r['kernel']==kernel and r['compiler']==compiler and r['opt']=='2' and tuple(int(r[k]) for k in ['a','b','c'])==inputs)
   data[i].append(int(row['cycles'])/(MASTER_HZ/16)*1000)
  row=next(r for r in z if r['kernel']==kernel and r['optimization']=='speed' and tuple(int(r[k]) for k in ['a','b','c'])==inputs)
  data[3].append(int(row['tstates'])/args.z80_hz*1000)
 fig,ax=plt.subplots(figsize=(13,9));y=np.arange(len(labels));colors=['#2C5B9E','#00816E','#C86925','#8B4DB3']
 names=['6809 · Rust O2','6809 · LLVM C O2','6809 · CMOC O2','Z80 · SDCC --opt-code-speed']
 for i in range(4):ax.barh(y+(i-1.5)*.19,data[i],height=.18,label=names[i],color=colors[i])
 ax.set_yticks(y,labels);ax.invert_yaxis();ax.set_xscale('log');ax.set_xlabel('Milliseconds (log scale) · lower is faster');ax.grid(axis='x',alpha=.2);ax.set_axisbelow(True)
 ax.set_title('Identical kernel inputs · stated clock scenarios',loc='left',pad=42,fontsize=18)
 ax.text(0,1.035,f'6809 E clock {MASTER_HZ/16/1e6:.6f} MHz · Z80 clock {args.z80_hz/1e6:g} MHz · entry through return',transform=ax.transAxes,color='#526377')
 ax.legend(loc='upper left',bbox_to_anchor=(0,-.07),ncol=2,frameon=False)
 fig.text(.02,.012,'Flat-memory CPU timings, not a whole-machine ZX81/CoCo benchmark. No Z80 video contention, interrupts, wait states or OS.\nDifferent languages/compilers and clock rates confound architectural comparisons. See the provenance manifest for the exact measurement sources.',fontsize=9,color='#526377')
 fig.tight_layout(rect=(0,.10,1,1))
 for ext in ['png','svg','pdf']:fig.savefig(out/('timing-scenarios.'+ext),dpi=180)
 (out/'provenance.json').write_text(json.dumps(dict(m6809=str(args.m6809),m6809_sha256=hashlib.sha256(args.m6809.read_bytes()).hexdigest(),z80=str(args.z80),z80_sha256=hashlib.sha256(args.z80.read_bytes()).hexdigest(),m6809_hz=MASTER_HZ/16,z80_hz=args.z80_hz),indent=2)+'\n')
if __name__=='__main__':main()
