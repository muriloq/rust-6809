#!/usr/bin/env python3
"""Bounded prefix reduction of a retained, repeatable std differential failure.

Recomputes each candidate's explicit oracle with Python. Keeps the original case,
seed/key/profile/optimization, all candidates, commands, diagnostics and assembly.
Only host-PASS semantic failures qualify; infrastructure/timeouts are not reduced.
This finds a smaller failing prefix, not a globally minimal Rust program.
"""
import argparse,json,subprocess,sys
from pathlib import Path
from differential_std import specs
ROOT=Path(__file__).resolve().parents[1]

def reduce_prefix(length,fails,budget):
 best=length;attempts=0
 # Halving works without assuming failures are monotone. A passing candidate
 # leaves best unchanged; linear tail attempts remain bounded by the budget.
 candidates=list(dict.fromkeys([max(1,length//(2**i)) for i in range(1,8)]+list(range(length-1,0,-1))))
 for n in candidates:
  if n>=best:continue
  if attempts>=budget:break
  attempts+=1
  if fails(n):best=n
 return best

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('campaign',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--max-attempts',type=int,default=8);a=p.parse_args()
 out=a.output.resolve()
 if out.exists() or not 1<=a.max_attempts<=32:p.error('fresh output and 1..32 attempts required')
 out.mkdir(parents=True);campaign=a.campaign.resolve();selected=None
 for platform in ['decb','hdbdos','os9']:
  data=json.loads((campaign/platform/'summary.json').read_text())
  for row in data['results']:
   if row.get('host')=='PASS' and not row.get('verified') and row.get('status') in ['WRONG_RESULT','PANIC_OR_TRAP']:
    selected=(platform,row);break
  if selected:break
 if selected is None:raise SystemExit('UNSUPPORTED: no retained host-PASS semantic discrepancy to reduce')
 platform,row=selected;parts=row['id'].split('_');seed=int(parts[2]);key=int(parts[3][1:])
 info=next(v for v in json.loads((campaign/'inputs.json').read_text()) if v['seed']==seed);attempts=[]
 def signature(r):return r.get('status'),r.get('child_exit')
 def fails(steps):
  folder=out/('steps-'+str(steps));folder.mkdir();fixtures=folder/'fixtures';fixtures.mkdir()
  cases,inputs=specs(fixtures,[seed],steps,[key]);manifest=folder/'cases.json';manifest.write_text(json.dumps(cases,indent=2)+'\n');(folder/'inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
  tool='tools/test_std_os9.py' if platform=='os9' else 'tools/test_std.py'
  cmd=[sys.executable,tool,'--manifest',str(manifest),'--output',str(folder/'execution'),'--sysroot',str(campaign/platform/'sysroot'),'--opt',row['opt'],'--jobs','1']
  if platform=='os9':cmd+=['--profile',row['profile']]
  else:cmd+=['--storage',platform]
  with (folder/'command.log').open('w') as log:
   log.write(repr(cmd)+'\n');log.flush();subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=600)
  candidate=json.loads((folder/'execution/summary.json').read_text())['results'][0]
  reproduced=candidate.get('host')=='PASS' and not candidate.get('verified') and signature(candidate)==signature(row)
  attempts.append(dict(steps=steps,reproduced=reproduced,result=candidate));return reproduced
 if not fails(info['steps']):raise SystemExit('failure did not reproduce; all evidence retained')
 best=reduce_prefix(info['steps'],fails,a.max_attempts)
 (out/'summary.json').write_text(json.dumps(dict(status='REPRODUCED',original=row,original_steps=info['steps'],reduced_steps=best,attempts=attempts,limitation='bounded prefix reduction; no global minimality or fault attribution claim'),indent=2)+'\n')
 print('REPRODUCED:',info['steps'],'->',best,'operations')
if __name__=='__main__':main()
