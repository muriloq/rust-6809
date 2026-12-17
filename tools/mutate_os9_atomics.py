#!/usr/bin/env python3
"""Deliberately bypass the process gate and require the OS-9 oracle to fail."""
import argparse,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--profile',choices=['nitros9-l1','nitros9-l2'],default='nitros9-l2');a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 case=next(s for s in json.loads((ROOT/'tests/os9_atomics.json').read_text())if s['id']=='atomic_os9_signals');case['native_probes']=['tests/adapters/os9_signal_bad_gate.S'];case['native_link_args']=['-Wl,--wrap=coco_os9_signal_take']
 manifest=out/'mutant.json';manifest.write_text(json.dumps([case],indent=2)+'\n')
 with(out/'run.log').open('w')as log:r=subprocess.run([sys.executable,str(ROOT/'tools/smoke.py'),'--manifest',str(manifest),'--target','os9','--os9-profile',a.profile,'--results-dir',str(out/'execution'),'--jobs','2'],cwd=ROOT,stdout=log,stderr=log,timeout=600)
 from os9 import PROFILES
 rows=json.loads((out/'execution'/(PROFILES[a.profile]['result_id']+'-summary.json')).read_text());ok=r.returncode==1 and len(rows)==2 and all(row['host']=='PASS'and row['status']=='WRONG_RESULT'and len(row['vectors'])==2 and all(v['status']=='WRONG_RESULT'and v.get('actual')==5 and not v['verified']for v in row['vectors'])for row in rows)
 (out/'summary.json').write_text(json.dumps(dict(status='PASS'if ok else'FAIL',mutation='dispatch signal despite active process section',profile=a.profile,results=rows),indent=2)+'\n');return 0 if ok else 1
if __name__=='__main__':raise SystemExit(main())
