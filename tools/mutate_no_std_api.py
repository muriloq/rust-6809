#!/usr/bin/env python3
"""A defined carry-flag corruption must fail all active O0/O2 transports."""
import argparse,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 spec=next(c for c in json.loads((ROOT/'tests/no_std_api_execution.json').read_text())if c['id']=='combo_api_intrinsics_bits')
 text=(ROOT/spec['source']).read_text();needle='let add=add_with_overflow(a,b);'
 if text.count(needle)!=1:raise ValueError('mutation site changed')
 source=out/'carry-mutant.rs';source.write_text(text.replace(needle,needle+'\n #[cfg(target_arch="mc6809")]let add=(add.0,false);'))
 spec['source']=str(source);spec['vectors']=[next(v for v in spec['vectors']if v['input']==[65535,1,7])]
 manifest=out/'cases.json';manifest.write_text(json.dumps([spec],indent=2)+'\n');results=[]
 for profile in ['hdbdos','nitros9-l1','nitros9-l2']:
  dest=out/profile
  cmd=[sys.executable,'tools/smoke.py','--manifest',str(manifest),'--results-dir',str(dest),'--jobs','2','--overflow-checks','on','--target','decb'if profile=='hdbdos'else'os9']
  cmd+=['--storage','hdbdos']if profile=='hdbdos'else['--os9-profile',profile]
  with(out/(profile+'.log')).open('w')as log:r=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=log,timeout=600)
  summaries=list(dest.glob('*-summary.json'))
  if len(summaries)!=1:raise ValueError('missing mutation results')
  rows=json.loads(summaries[0].read_text())
  if r.returncode!=1 or len(rows)!=2:raise ValueError('mutation unexpectedly succeeded')
  for row in rows:
   if row['host']!='PASS'or row['status']!='WRONG_RESULT'or len(row['vectors'])!=1:raise ValueError(row)
   v=row['vectors'][0]
   if v['actual']!=0xbad45001 or v['verified']:raise ValueError('oracle missed carry corruption')
   results.append(dict(profile=profile,opt=row['optimization'],detected=True,actual=v['actual']))
 (out/'summary.json').write_text(json.dumps(dict(status='PASS',mutation='suppress target addition overflow flag',results=results),indent=2)+'\n')
if __name__=='__main__':main()
