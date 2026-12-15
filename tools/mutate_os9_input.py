#!/usr/bin/env python3
"""Change one physical key, retaining Rust inputs and explicit expected output."""
import argparse,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    cases=json.loads((ROOT/'tests/os9_input_cases.json').read_text())
    case=cases[0];case['vectors']=case['vectors'][:1]
    case['vectors'][0]['keyboard_protocol']['keys'][0]=66 # expected input remains A=65
    manifest=out/'wrong-key.json';manifest.write_text(json.dumps(cases,indent=2)+'\n')
    cmd=[sys.executable,'tools/smoke.py','--manifest',str(manifest),'--target','os9','--os9-profile','nitros9-l2','--results-dir',str(out/'execution')]
    with (out/'execution.log').open('w')as log:
        result=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=log,timeout=300)
    assert result.returncode==1,result.returncode
    rows=[]
    for opt in ['0','2']:
        path=out/'execution/nitros9-l2'/case['id']/('O'+opt)/'result.json'
        result=json.loads(path.read_text());assert result['host']=='PASS' and result['status']=='WRONG_RESULT',result
        vector=result['vectors'][0]
        assert vector['status']=='WRONG_RESULT' and vector['actual']==0xba740042,vector
        assert vector['child_exit']==0 and vector['completed'] and vector['locations'],vector
        assert vector['resources']['keyboard_protocol_complete'] is False,vector
        assert [e['phase'] for e in vector['resources']['external_keyboard_events']]==[1,2,7],vector
        rows.append(dict(opt=opt,expected=vector['expected'],actual=vector['actual'],detected=True))
    (out/'summary.json').write_text(json.dumps(dict(status='PASS',checks=rows),indent=2)+'\n')
    print('OS-9 wrong-key mutation PASS')
if __name__=='__main__':main()
