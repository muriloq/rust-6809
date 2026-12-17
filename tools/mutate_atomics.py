#!/usr/bin/env python3
"""Require independent mask probes to detect corrupt atomic restore glue."""
import argparse,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 case=next(c for c in json.loads((ROOT/'tests/atomics.json').read_text())if c['id']=='atomic_masks');case['native_probes']+=["tests/adapters/atomic_bad_restore.S"];case['native_link_args']=['-Wl,--wrap=coco_critical_restore']
 manifest=out/'mutant.json';manifest.write_text(json.dumps([case],indent=2)+'\n')
 with(out/'run.log').open('w')as log:r=subprocess.run([sys.executable,str(ROOT/'tools/smoke.py'),'--manifest',str(manifest),'--target','decb','--storage','hdbdos','--results-dir',str(out/'execution')],cwd=ROOT,stdout=log,stderr=log,timeout=360)
 rows=json.loads((out/'execution/decb-summary.json').read_text());ok=r.returncode==1 and len(rows)==2 and all(row['status']=='WRONG_RESULT'and len(row['vectors'])==2 and all(v['status']=='WRONG_RESULT'and v.get('actual')==2 and not v['verified']for v in row['vectors'])for row in rows)
 (out/'summary.json').write_text(json.dumps(dict(status='PASS'if ok else'FAIL',mutation='corrupt saved FIRQ mask',expected='WRONG_RESULT=2 at O0/O2 on both vectors',results=rows),indent=2)+'\n');return 0 if ok else 1
if __name__=='__main__':raise SystemExit(main())
