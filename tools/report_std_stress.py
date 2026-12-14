#!/usr/bin/env python3
"""Summarize audited std stress, memory and parser improvement without hiding L1 limits."""
import argparse,hashlib,json,re,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--audit',type=Path,required=True);p.add_argument('--l1',type=Path,required=True);p.add_argument('--l1-limits',type=Path,required=True);p.add_argument('--baseline-parser',type=Path,default=ROOT/'benchmarks/results/parser-os9-2026-12-14.json');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 audit=a.audit.resolve();ci=read(audit/'summary.json');assert ci['mode']=='audit' and ci['status']=='PASS'
 std={n:read(audit/('std-'+n+'-report.json')) for n in ['decb','hdbdos','os9']}
 diff={n:read(audit/('differential-'+n+'-report.json')) for n in std}
 memory=read(audit/'std-memory-report.json');parser=read(audit/'parser-report.json');old=read(a.baseline_parser);l1=read(a.l1);limits=read(a.l1_limits/'summary.json')
 assert all(r['status']=='PASS' for r in [*std.values(),*diff.values(),memory,parser,l1,old])
 assert old['source_sha256']==parser['source_sha256'] and old['vectors_per_execution']==parser['vectors_per_execution']==21
 def values(r):return {(x['profile'],x['opt']):x['summed_conversion_guest_seconds'] for x in r['totals']}
 before,after=values(old),values(parser);assert before.keys()==after.keys()
 comparisons=[dict(profile=k[0],opt=k[1],before_seconds=before[k],after_seconds=after[k],speedup=statistics.median(before[k])/statistics.median(after[k])) for k in sorted(before)]
 limit_rows=[]
 for row in limits['results']:
  f=a.l1_limits/row['profile']/row['id']/('O'+row['opt'])/'vector-001/status';packet=f.read_bytes()
  assert row['status']=='RUNNER_ERROR' and row['host']=='PASS' and packet==b'EXIT\x01\xcf'
  limit_rows.append(dict(id=row['id'],opt=row['opt'],status='OS9_FORK_MEMORY_LIMIT',supervisor_packet_hex=packet.hex(),evidence=str(f),sha256=sha(f)))
 count=lambda r:r.get('verified_coco_executions',r.get('verified_os9_executions'))
 match=re.search(r'Ran (\d+) tests[^\n]*\n\nOK\s*$',(audit/'unit.log').read_text());assert match
 arena=re.search(r'test result: ok\. (\d+) passed; 0 failed', (audit/'arena.log').read_text());assert arena
 mutation=read(audit/'div10-mutation/summary.json');assert mutation['status']=='PASS' and mutation['observed']['child_exit']==101
 result=dict(status='PASS',compiler_pins=std['decb']['compiler_pins'],unit_tests=int(match[1]),arena_tests=int(arena[1]),
  std={n:dict(host=r['host_executions'],target=count(r),profiles=r.get('profile_counts')) for n,r in std.items()},
  std_total=sum(count(r) for r in std.values()),differential={n:dict(host=r['host_executions'],target=count(r)) for n,r in diff.items()},
  differential_total=sum(count(r) for r in diff.values()),memory=memory,parser= dict(scope=parser['kind'],quantization_seconds=1,comparisons=comparisons),
  division_oracle=dict(radix_steps=2560,full_width_vectors=534,hardware_instruction='original MC6809 MUL',deliberate_mutation_detected=True),
  os9_l1=dict(small_program_verified_executions=count(l1),large_program_limits=limit_rows),
  limitations=['Selected CoCo std platform, not full upstream std or arbitrary-crate compatibility','Observed stack interval excludes CRT, OS-9 common kernel page and IRQ frames; heap is Rust arena block bytes','True NitrOS-9 Level 3 remains unsupported','Physical hardware and remote GitHub execution were not performed'],
  audit_root=str(audit),audit_summary_sha256=sha(audit/'summary.json'))
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2)+'\n')
 print('PASS:',result['std_total'],'std,',result['differential_total'],'differential,',len(memory['results']),'memory measurements')
if __name__=='__main__':main()
