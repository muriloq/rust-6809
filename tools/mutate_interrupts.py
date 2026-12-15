#!/usr/bin/env python3
"""Prove that independent IRQ and device oracles reject deliberate errors."""
import argparse,json,os,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 cases=json.loads((ROOT/'tests/firmware_cases.json').read_text());rows=[]
 original=(ROOT/'runtime/interrupts.S').read_text();assert original.count(' std <0x00')==2
 mutant=out/'bad-restore.S';mutant.write_text(original.replace(' std <0x00',' std <0x02',1))
 irq=next(c for c in cases if c['id']=='runtime_interrupt_preservation');irq['firmware_interrupt_adapter']=str(mutant);irq['vectors']=[v for v in irq['vectors']if v['input'][2]&1==0]
 inputs=next(c for c in cases if c['id']=='runtime_basic_inputs');inputs['vectors']=inputs['vectors'][:1];inputs['vectors'][0]['devices']['axes'][0]=65535
 for name,case,error in [('scratch-restoration',irq,0xbad40002),('external-axis',inputs,0xba51003f)]:
  manifest=out/(name+'.json');manifest.write_text(json.dumps([case],indent=2)+'\n')
  dest=out/name;cmd=[sys.executable,'tools/smoke.py','--manifest',str(manifest),'--target','rom','--reuse-rom','--results-dir',str(dest)]
  with (out/(name+'.log')).open('w')as log:r=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=log,timeout=300)
  assert r.returncode==1,(name,r.returncode)
  for level in ['0','2']:
   result=json.loads((dest/'rom'/case['id']/('O'+level)/'result.json').read_text())
   assert result['host']=='PASS' and result['status']=='WRONG_RESULT',result
   assert all(v['status']=='WRONG_RESULT' and v['actual']==error and v.get('result_canaries') for v in result['vectors']),result
   rows.append(dict(mutation=name,opt=level,detected=True,actual=error,vectors=len(result['vectors'])))
 (out/'summary.json').write_text(json.dumps(dict(status='PASS',checks=rows),indent=2)+'\n');print('interrupt/device mutation controls PASS')
if __name__=='__main__':main()
