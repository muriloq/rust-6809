#!/usr/bin/env python3
"""Require each active transport to reject a one-byte memory-check corruption."""
import argparse,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    original=(ROOT/'tests/cases/combo_layout_memory.rs').read_text()
    assert original.count('.add(127+i)')==1
    mutant=out/'mutant.rs';mutant.write_text(original.replace('.add(127+i)','.add((if cfg!(target_arch="mc6809"){128}else{127})+i)'))
    spec=next(c for c in json.loads((ROOT/'tests/no_std_combinations.json').read_text())if c['id']=='combo_layout_memory')
    spec['source']=str(mutant);spec['vectors']=spec['vectors'][:1]
    manifest=out/'cases.json';manifest.write_text(json.dumps([spec],indent=2)+'\n')
    results=[]
    for profile in ['hdbdos','nitros9-l1','nitros9-l2']:
        dest=out/profile
        cmd=[sys.executable,'tools/smoke.py','--manifest',str(manifest),'--results-dir',str(dest),'--jobs','2','--target','decb'if profile=='hdbdos'else'os9']
        cmd+=['--storage','hdbdos']if profile=='hdbdos'else['--os9-profile',profile]
        with(out/(profile+'.log')).open('w')as log:r=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=log,timeout=600)
        summaries=list(dest.glob('*-summary.json'));assert len(summaries)==1
        rows=json.loads(summaries[0].read_text());assert r.returncode==1 and len(rows)==2
        for row in rows:
            assert row['host']=='PASS'and row['status']=='WRONG_RESULT',row
            assert len(row['vectors'])==1 and row['vectors'][0]['actual']==0xbad20001 and not row['vectors'][0]['verified']
            results.append(dict(profile=profile,opt=row['optimization'],detected=True,actual=0xbad20001))
    (out/'summary.json').write_text(json.dumps(dict(status='PASS',mutation='read one byte beyond the copied range',results=results),indent=2)+'\n')
if __name__=='__main__':main()
