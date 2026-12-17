#!/usr/bin/env python3
"""Compare retained before/after frames using explicit metric definitions."""
import argparse,json
from pathlib import Path
from alloc_stack_frames import reservations
from report_results import sections
from test_no_std import sha

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--before',type=Path,required=True);p.add_argument('--after',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 def load(root):
  state=json.loads((root/'summary.json').read_text())
  if state['status']!='PASS':raise ValueError('incomplete campaign')
  resource=json.loads((Path(state['resource_root'])/'summary.json').read_text())
  evidence=json.loads((root/'execution-evidence.json').read_text())['cases']
  return resource['results'],evidence
 before,old_cases=load(a.before);after,new_cases=load(a.after);rows=[]
 for old in before:
  if old['id']!='alloc_fragmentation':continue
  new=next(r for r in after if all(r[k]==old[k]for k in ['id','profile','opt']))
  def static(row,cases):
   case=next(c for c in cases if all(c[k]==row[k]for k in ['id','profile','opt']))
   folder=Path(case['evidence']);binary=folder/('test.bin'if case['target']=='decb'else'test.os9')
   if sha(binary)!=row['binary_sha256']:raise ValueError('retained binary changed')
   sec=sections(folder/'program.map');frames=reservations((folder/'regression.s').read_text())
   return sec.get('.text',0)+sec.get('.rodata',0),frames
  old_code,old_frames=static(old,old_cases);new_code,new_frames=static(new,new_cases)
  common={tuple(v['input'])for v in old['samples']} & {tuple(v['input'])for v in new['samples']}
  old_peak=max(v['resources']['peak_stack_bytes']for v in old['samples']if tuple(v['input'])in common)
  new_peak=max(v['resources']['peak_stack_bytes']for v in new['samples']if tuple(v['input'])in common)
  def frame(frames,part):return max((f['fixed_reservation_bytes']for f in frames if part in f['symbol']),default=0)
  rows.append(dict(profile=old['profile'],opt=old['opt'],compared_inputs=sorted(common),before_stack_bytes_common=old_peak,after_stack_bytes_common=new_peak,after_stack_bytes_all_inputs=new['peak_stack_bytes'],stack_saved_bytes_common=old_peak-new_peak,
   before_code_and_rodata_bytes=old_code,after_code_and_rodata_bytes=new_code,
   before_fixed_exercise_frame=frame(old_frames,'8exercise'),after_fixed_exercise_frame=frame(new_frames,'8exercise'),after_fixed_rounds_frame=frame(new_frames,'6rounds'),after_fixed_holes_frame=frame(new_frames,'5holes'),
   after_largest_allocator_frame=max((f['fixed_reservation_bytes']for f in new_frames if f['category']=='allocator/runtime'),default=0),
   peak_components_saved_common=(old_code+old['static_ram_bytes']+old_peak)-(new_code+new['static_ram_bytes']+new_peak)))
 a.output.write_text(json.dumps(dict(status='PASS',scope='Historical before snapshot versus current after; compare identical input vectors. Fixed prologue reservations exclude register saves/alignment/callees; observed call-chain stack is the primary measure. Code+read-only+writeable static+observed stack is not the OS total reserved footprint.',rows=rows),indent=2)+'\n')
 print('PASS before/after frame comparison',a.output)
if __name__=='__main__':main()
