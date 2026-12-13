#!/usr/bin/env python3
"""An isolated broken scratch-bank restore must produce verified-completion wrong results."""
import argparse,json,subprocess,sys
from pathlib import Path
from smoke import ROOT


def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,default=ROOT/'build/irq-mutation-proof');args=p.parse_args()
 out=args.output.resolve()
 if out.exists():p.error('refusing to overwrite evidence')
 out.mkdir(parents=True)
 source=(ROOT/'runtime/irq.S').read_text();count=source.count(' std <0x')
 if count!=12:raise RuntimeError('review mutation for the changed scratch-bank restore')
 lines=[' nop' if line.startswith(' std <0x') else line for line in source.splitlines()]
 mutant=out/'mutant.S';mutant.write_text('\n'.join(lines)+'\n')
 cases=[c for c in json.loads((ROOT/'tests/runtime_cases.json').read_text()) if c['id']=='runtime_irq']
 cases[0]['irq_adapter']=str(mutant);manifest=out/'cases.json';manifest.write_text(json.dumps(cases,indent=2)+'\n')
 command=[sys.executable,str(ROOT/'tools/smoke.py'),'--manifest',str(manifest),'--case','runtime_irq','--target','rom','--reuse-rom','--results-dir',str(out/'results')]
 with (out/'run.log').open('w') as stream:code=subprocess.run(command,stdout=stream,stderr=subprocess.STDOUT).returncode
 results=json.loads((out/'results/rom-summary.json').read_text())
 caught={r['optimization']:sum(v['status']=='WRONG_RESULT' and v.get('returned_from_main',False) for v in r.get('vectors',[])) for r in results}
 passed=code!=0 and set(caught)=={'0','2'} and all(caught.values())
 (out/'summary.json').write_text(json.dumps(dict(status='PASS' if passed else 'FAIL',mutation='omit twelve scratch-bank stores; retain stack pops and RTI',caught_completed_wrong_results=caught,child_exit=code),indent=2)+'\n')
 print('PASS' if passed else 'FAIL',caught)
 return 0 if passed else 1
if __name__=='__main__':raise SystemExit(main())
