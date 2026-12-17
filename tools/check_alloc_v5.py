#!/usr/bin/env python3
"""Require retained v5 allocation paths and observed failure counts on every vector."""
import argparse,json,re
from pathlib import Path

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 state=json.loads((a.run/'summary.json').read_text())
 if state['status']!='PASS':raise ValueError('campaign is not PASS')
 evidence=json.loads((a.run/'execution-evidence.json').read_text())['cases'];resource=json.loads((Path(state['resource_root'])/'summary.json').read_text())['results']
 checked=0;paths=0
 for row in resource:
  if not row['id'].startswith('alloc_generated_v5_'):continue
  case=next(c for c in evidence if all(c[k]==row[k]for k in ['id','profile','opt']))
  folder=Path(case['evidence']);program=json.loads((folder.parents[3]/'program.json').read_text())
  for sample in row['samples']:
   count=sum(s['op']==13 for s in program['steps'])*(sample['input'][2]&3)
   if sample['resources']['heap_after']['failures']!=count:raise ValueError('failure injection not executed as modeled')
   checked+=1
  if row['opt']=='2':
   ir=(folder/'regression.ll').read_text()
   for name in ['9temporary','12fault_mutate']:
    body=re.search(r'^define [^\n]*'+name+r'[^\n]*\{(.*?)^}',ir,re.M|re.S)
    if not body or not re.search(r'call[^\n]*(?:finish_grow|try_reserve|5alloc)',body[1]):raise ValueError('allocation path eliminated '+name)
   paths+=1
 a.output.write_text(json.dumps(dict(status='PASS',verified_failure_vector_counts=checked,verified_optimized_configurations=paths,verified_optimized_helper_bodies=paths*2),indent=2)+'\n')
 print('PASS v5 retained paths and per-vector failure counts',checked,paths)
if __name__=='__main__':main()
