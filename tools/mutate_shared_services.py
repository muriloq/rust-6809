#!/usr/bin/env python3
"""Prove the descriptor-collision oracle detects a wrong directory close."""
import argparse,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 case=next(c for c in json.loads((ROOT/'tests/shared_services.json').read_text())if c['id']=='services_directory_collision')
 case['native_probes']=['tests/adapters/shared_wrong_dir_close.c'];case['native_link_args']=['-Wl,--wrap=coco_service_dir_close']
 manifest=out/'mutant.json';manifest.write_text(json.dumps([case],indent=2)+'\n')
 command=[sys.executable,str(ROOT/'tools/smoke.py'),'--manifest',str(manifest),'--target','decb','--storage','hdbdos','--opt','2','--results-dir',str(out/'execution')]
 with(out/'run.log').open('w')as log:run=subprocess.run(command,cwd=ROOT,stdout=log,stderr=log,timeout=300)
 rows=json.loads((out/'execution/decb-summary.json').read_text())
 passed=run.returncode==1 and len(rows)==1 and rows[0]['status']=='WRONG_RESULT'and all(v['status']=='WRONG_RESULT'and v.get('actual')==7 and not v['verified']for v in rows[0]['vectors'])and len(rows[0]['vectors'])==2
 (out/'summary.json').write_text(json.dumps(dict(status='PASS'if passed else'FAIL',mutation='close a legacy directory as a shared file descriptor',expected_detection='WRONG_RESULT with 7 on both runtime vectors',smoke_exit=run.returncode,results=rows),indent=2)+'\n')
 return 0 if passed else 1
if __name__=='__main__':raise SystemExit(main())
