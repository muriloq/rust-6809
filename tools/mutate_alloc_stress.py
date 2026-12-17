#!/usr/bin/env python3
"""Ensure successful unexpected allocation cannot satisfy an OOM oracle."""
import argparse,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 spec=next(c for c in json.loads((ROOT/'tests/alloc_stress.json').read_text())if c['id']=='alloc_oom_vec')
 source=(ROOT/spec['rust_verifier']).read_text();old='if s.fail{s.fail=false;s.injected+=1;return core::ptr::null_mut();}'
 if source.count(old)!=1:raise ValueError('mutation site changed')
 mutant=out/'allocator-mutant.rs';mutant.write_text(source.replace(old,'if s.fail{s.fail=false;s.injected+=1;#[cfg(not(target_arch="mc6809"))]return core::ptr::null_mut();}'))
 spec['rust_verifier']=str(mutant);spec['vectors']=spec['vectors'][:1]
 manifest=out/'cases.json';manifest.write_text(json.dumps([spec],indent=2)+'\n');records=[]
 for profile in ['hdbdos','nitros9-l1','nitros9-l2']:
  folder=out/profile;cmd=[sys.executable,'tools/smoke.py','--manifest',str(manifest),'--results-dir',str(folder),'--case','alloc_oom_vec','--jobs','2','--overflow-checks','on','--target','decb'if profile=='hdbdos'else'os9']
  cmd+=['--storage','hdbdos']if profile=='hdbdos'else['--os9-profile',profile]
  with(out/(profile+'.log')).open('w')as log:r=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=log,timeout=600)
  paths=list(folder.glob('*-summary.json'))
  if len(paths)!=1:raise ValueError('missing mutation evidence')
  rows=json.loads(paths[0].read_text())
  if r.returncode!=1 or len(rows)!=2:raise ValueError('unexpected successful mutation')
  for row in rows:
   if row['host']!='PASS'or row['status']!='WRONG_RESULT'or len(row['vectors'])!=1:raise ValueError(row)
   vector=row['vectors'][0]
   if vector['actual']!=0xbad51002 or vector['verified']:raise ValueError('OOM oracle missed allocation success')
   records.append(dict(profile=profile,opt=row['optimization'],detected=True,actual=vector['actual']))
 (out/'summary.json').write_text(json.dumps(dict(status='PASS',mutation='target allocator ignores armed OOM failure',results=records),indent=2)+'\n')
if __name__=='__main__':main()
