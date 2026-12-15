#!/usr/bin/env python3
"""Force redirected stdin to be treated as a TTY, reproducing CR corruption.

Only this test's link uses --wrap. Installed runtime and explicit oracles stay
unchanged. Verified guest completion with panic 101 is required for detection.
"""
import argparse,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    probe=out/'force-terminal.c'
    probe.write_text('int __wrap_coco_std_is_terminal(int fd){(void)fd;return 1;}\n')
    specs=json.loads((ROOT/'tests/std/stdin_binary.json').read_text())[:2]
    for spec in specs:
        spec['native_probes']=[str(probe)]
        spec['native_link_args']=['-Wl,--wrap=coco_std_is_terminal']
    manifest=out/'cases.json';manifest.write_text(json.dumps(specs,indent=2)+'\n')
    cmd=[sys.executable,ROOT/'tools/test_std_os9.py','--manifest',manifest,'--profile','nitros9-l1','--output',out/'execution','--jobs','4']
    with (out/'execution.log').open('w')as log:
        result=subprocess.run(list(map(str,cmd)),cwd=ROOT,stdout=log,stderr=log,timeout=600)
    if result.returncode!=1:raise RuntimeError('mutation campaign must fail')
    report=json.loads((out/'execution/summary.json').read_text());checks=[]
    for row in report['results']:
        if not(row['host']=='PASS'and row['status']=='PANIC_OR_TRAP'and row.get('child_exit')==101 and row.get('completed')):
            raise RuntimeError('not a verified CR corruption detection: '+str(row))
        checks.append(dict(id=row['id'],opt=row['opt'],status=row['status'],child_exit=row['child_exit'],completed=True))
    if len(checks)!=4:raise RuntimeError('missing mutation results')
    (out/'summary.json').write_text(json.dumps(dict(status='PASS',checks=checks),indent=2)+'\n')
    print('stdin CR corruption mutation PASS')
if __name__=='__main__':main()
