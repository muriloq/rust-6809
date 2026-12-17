#!/usr/bin/env python3
"""Extend resource policy for v5, preserving prior ceilings under explicit units."""
import argparse,json
from pathlib import Path
from alloc_resource_limits import proposed
from profile_alloc_stress import check_limits
from report_results import sections
from test_no_std import sha


def extend(rows,previous_limits,previous_rows):
 limits={}
 for key,old in previous_limits.items():
  before=previous_rows[key]
  # Historical code_bytes was .text only on OS-9. Charge the identical
  # baseline .rodata bytes in both the metric and its migrated ceiling.
  limits[key]=dict(old,code_bytes=old['code_bytes']+before['read_only_bytes'])
 fresh=proposed(rows)
 for row in rows:
  key=row['profile']+'/'+row['id']+'/O'+row['opt']
  if key not in limits:limits[key]=fresh[key]
  elif row['id']=='alloc_fragmentation':
   limits[key]['peak_stack_bytes']=min(limits[key]['peak_stack_bytes'],fresh[key]['peak_stack_bytes'],1408)
 check_limits(rows,limits)
 return limits


def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--resources',type=Path,required=True);p.add_argument('--previous-run',type=Path,required=True)
 p.add_argument('--previous-limits',type=Path,default=Path('tests/alloc_resource_limits.json'));p.add_argument('--output',type=Path,default=Path('tests/alloc_resource_limits_v5.json'));a=p.parse_args()
 if a.output.exists():p.error('refusing to replace existing ceilings')
 current=json.loads(a.resources.read_text())
 if current['status']!='PASS':raise ValueError('complete current measurement required')
 prior=json.loads((a.previous_run/'summary.json').read_text());prior_resource=json.loads((Path(prior['resource_root'])/'summary.json').read_text())
 prior_cases=json.loads((a.previous_run/'execution-evidence.json').read_text())['cases'];before={}
 for row in prior_resource['results']:
  case=next(c for c in prior_cases if all(c[k]==row[k]for k in ['id','profile','opt']))
  folder=Path(case['evidence']);binary=folder/('test.bin'if case['target']=='decb'else'test.os9')
  if sha(binary)!=row['binary_sha256']:raise ValueError('before binary changed')
  sec=sections(folder/'program.map')
  if sec['.text']!=row['code_bytes']:raise ValueError('before metric is not the recorded .text metric')
  before[row['profile']+'/'+row['id']+'/O'+row['opt']]=dict(row,read_only_bytes=sec.get('.rodata',0))
 limits=extend(current['results'],json.loads(a.previous_limits.read_text()),before)
 a.output.write_text(json.dumps(limits,indent=2)+'\n')
 print('PASS preserved old ceilings, tightened fragmentation stack, added new v5 cases:',len(limits))
if __name__=='__main__':main()
