#!/usr/bin/env python3
"""Publish bounded correctness/resource evidence from the completed allocator gate."""
import argparse,csv,json,re
from pathlib import Path
from test_no_std import ROOT,sha
from profile_alloc_stress import check_limits
from memory_profile import footprint

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 run=a.run.resolve();state=json.loads((run/'summary.json').read_text())
 if state['status']!='PASS':raise ValueError('campaign is incomplete')
 for name,value in state['inputs'].items():
  if sha(ROOT/name)!=value:raise ValueError('campaign input changed: '+name)
 resource_path=Path(state['resource_root'])/'summary.json';resources=json.loads(resource_path.read_text())
 if resources['status']!='PASS':raise ValueError('resource measurement incomplete')
 limits=Path(state.get('resource_limits_path',ROOT/'tests/alloc_resource_limits.json'))
 if sha(limits)!=state['resource_limits_sha256']:raise ValueError('resource policy changed')
 check_limits(resources['results'],json.loads(limits.read_text()))
 evidence=json.loads((run/'execution-evidence.json').read_text());units=(run/'units.log').read_text()
 if not units.rstrip().endswith('OK'):raise ValueError('unit suite did not pass')
 result=dict(state,units=int(re.search(r'Ran (\d+) tests',units)[1]),
  llvm_sha256=evidence['llvm_sha256'],raw_run=str(run),functional_summary_sha256=sha(run/'execution-evidence.json'),
  resource_summary_sha256=sha(resource_path),resource_observer_sha256=resources['observer_sha256'],
  negative_oom=json.loads((run/'negative-oom/summary.json').read_text()),
  scope='HDB-DOS/CoCo 1-2 64 KiB, NitrOS-9 I/CoCo 1-2, II/CoCo 3; emulator verification only; no ROM application or Level III support claim',
  per_profile={},resources=[])
 for profile in ['hdbdos','nitros9-l1','nitros9-l2']:
  rows=[r for r in resources['results']if r['profile']==profile]
  result['per_profile'][profile]=dict(configurations=len(rows),functional_executions=sum(r['vectors']for r in evidence['cases']if r['profile']==profile),
   profiled_executions=sum(len(r['samples'])for r in rows),max_stack_bytes=max(r['peak_stack_bytes']for r in rows),max_global_heap_bytes=max(r['peak_heap_bytes']for r in rows))
 for r in resources['results']:
  folder=Path(state['resource_root'])/r['profile']/r['id']/('O'+r['opt'])
  if json.loads((folder/'resources.json').read_text())!=r:raise ValueError('resource aggregate differs from raw record')
  case=next(c for c in evidence['cases']if all(c[k]==r[k]for k in ['id','profile','opt']))
  from profile_alloc_stress import check_vector_coverage
  check_vector_coverage(r,json.loads((Path(case['evidence'])/'vectors.json').read_text()))
  for i,sample in enumerate(r['samples'],1):
   raw=folder/(f'vector-{i:03}.json'if r['profile']=='hdbdos'else f'vector-{i:03}/result.json')
   if json.loads(raw.read_text())!=sample or sample['status']!='PASS'or not sample['verified']:raise ValueError('raw profile result differs')
  item={k:r[k]for k in ['id','profile','opt','binary_sha256','code_bytes','static_ram_bytes','peak_stack_bytes','peak_heap_bytes','allocations','failures','measured_inputs','text_bytes','read_only_bytes','prologue_frames']}
  if r['profile']!='hdbdos':
   case=next(c for c in evidence['cases']if all(c[k]==r[k]for k in ['id','profile','opt']))
   item['os9_declared_footprint']=footprint((Path(case['evidence'])/'test.os9').read_bytes())
  item['measured_vector_count']=len(r['samples'])
  result['resources'].append(item)
 result['limitations']=[str(state['seed_count'])+' grammar-'+str(state.get('grammar',4))+' seeds are bounded examples, not exhaustive fuzzing',
  'Resource peaks cover every explicit input vector; they are not universal upper bounds',
  'Global heap counters exclude the local Arena used by fragmentation (that pool is counted in stack)',
  'Static RAM includes reserved global arena; do not add peak global heap again',
  'OS-9 stack samples exclude kernel, IRQ and other-process instructions',
  'Physical CoCo/mini IDE validation remains pending; no unwinding or concurrent allocator claim',
  'Compiler may eliminate redundant source-level allocation operations; raw exhaustion has volatile pointer barriers, generated code is retained for inspection']
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2)+'\n')
 csvpath=a.output.with_suffix('.csv')
 with csvpath.open('w',newline='')as f:
  keys=['profile','id','opt','code_bytes','text_bytes','read_only_bytes','static_ram_bytes','peak_stack_bytes','peak_heap_bytes','allocations','failures','measured_vector_count'];writer=csv.DictWriter(f,fieldnames=keys);writer.writeheader()
  for r in result['resources']:writer.writerow({k:r[k]for k in keys})
 print('PASS published',a.output,csvpath)
if __name__=='__main__':main()
