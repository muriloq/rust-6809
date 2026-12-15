#!/usr/bin/env python3
"""Binary redirected stdin, real kernel TTY Enter and legacy BASIC text I/O."""
import argparse,json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('--output',required=True,type=Path);p.add_argument('--jobs',default=4,type=int);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);env=dict(os.environ);rows=[];py=sys.executable
    def stage(name,cmd):
        started=time.monotonic()
        try:
            with (out/(name+'.log')).open('w')as log:
                result=subprocess.run(list(map(str,cmd)),cwd=ROOT,env=env,stdout=log,stderr=log,timeout=900)
            status='PASS'if result.returncode==0 else'FAIL'
        except subprocess.TimeoutExpired:status='TIMEOUT'
        rows.append(dict(name=name,status=status,command=list(map(str,cmd)),seconds=time.monotonic()-started))
        (out/'summary.json').write_text(json.dumps(dict(status='RUNNING'if status=='PASS'else'FAIL',stages=rows),indent=2)+'\n')
        print(name,rows[-1]['status'],flush=True)
        if status!='PASS':raise SystemExit(1)
    stage('input-emulator',[py,'tools/setup_input_devices.py','--jobs',a.jobs])
    env['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
    stage('binary',[py,'tools/test_std_os9.py','--manifest','tests/std/stdin_binary.json','--profile','nitros9-l1','nitros9-l2','tandy-l2','tandy-l2-beta','tandy-windowing','--output',out/'binary','--jobs',a.jobs])
    stage('audit-binary',[py,'tools/report_std_os9.py',out/'binary','--output',out/'binary-report.json'])
    stage('mutation',[py,'tools/mutate_stdin.py','--output',out/'mutation'])
    stage('l1-exact',[py,'tools/test_std_os9.py','--manifest','tests/std/os9_l1.json','--cases','stdin_exact_l1','--profile','nitros9-l1','--output',out/'l1-exact','--jobs',a.jobs])
    stage('audit-l1-exact',[py,'tools/report_std_os9.py',out/'l1-exact','--output',out/'l1-exact-report.json'])
    stage('os9-lines',[py,'tools/test_std_os9.py','--cases','input_lines','--profile','nitros9-l2','tandy-l2','tandy-l2-beta','tandy-windowing','--output',out/'os9-lines','--jobs',a.jobs])
    stage('audit-os9-lines',[py,'tools/report_std_os9.py',out/'os9-lines','--output',out/'os9-lines-report.json'])
    for storage in ['decb','hdbdos']:
        stage(storage,[py,'tools/test_std.py','--cases','input_lines','--storage',storage,'--output',out/storage,'--jobs',a.jobs])
        stage('audit-'+storage,[py,'tools/report_std.py',out/storage,'--output',out/(storage+'-report.json')])
    (out/'summary.json').write_text(json.dumps(dict(status='PASS',stages=rows),indent=2)+'\n')
if __name__=='__main__':main()
