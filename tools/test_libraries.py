#!/usr/bin/env python3
"""One host/emulator qualification entry point for the four CoCo libraries."""
import argparse,json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--jobs',type=int,default=4);p.add_argument('--host-only',action='store_true');a=p.parse_args()
 out=a.output.resolve()
 if out.exists():p.error('use a fresh output directory')
 out.mkdir(parents=True);stages=[];py=sys.executable
 env=dict(os.environ,CARGO_HOME=str(ROOT/'.tools/cargo'),RUSTC=str(ROOT/'.tools/bootstrap/bin/rustc'),RUSTDOC=str(ROOT/'.tools/bootstrap/bin/rustdoc'),RUSTFLAGS='-Aunexpected_cfgs -Adeprecated',XROAR=str(ROOT/'.tools/xroar-input/bin/xroar'))
 def run(name,args,timeout=7200):
  start=time.monotonic()
  try:
   with (out/(name+'.log')).open('w')as log:r=subprocess.run(list(map(str,args)),cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=timeout)
   status='PASS'if r.returncode==0 else'FAIL'
  except subprocess.TimeoutExpired:status='TIMEOUT'
  stages.append(dict(name=name,status=status,command=list(map(str,args)),wall_seconds=time.monotonic()-start))
  (out/'summary.json').write_text(json.dumps(dict(status='RUNNING'if all(s['status']=='PASS'for s in stages)else'FAIL',host_only=a.host_only,stages=stages),indent=2)+'\n');print(name,status,flush=True)
  return status=='PASS'
 def finish():
  report=dict(status='PASS',host_only=a.host_only,stages=stages)
  (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');return 0
 for crate,features in [('coco-runtime','alloc,swap'),('coco-console',''),('coco-console','fonts'),('coco-graphics','fonts,embedded-graphics'),('coco-video','')]:
  cmd=[ROOT/'.tools/bootstrap/bin/cargo','test','--offline','--manifest-path',ROOT/'crates'/crate/'Cargo.toml']
  if features:cmd+=['--features',features]
  if not run('host-'+crate+('-features'if features else''),cmd,300):return 1
 if not run('docs',[py,'tools/check_library_docs.py'],300):return 1
 if a.host_only:return finish()
 if not run('input-emulator',[py,'tools/setup_input_devices.py']):return 1
 if not run('console',[py,'tools/test_console.py','--output',out/'console','--jobs',a.jobs]):return 1
 for target in ['decb','os9']:
  args=[py,'tools/smoke.py','--manifest','tests/graphics.json','--group','graphics','--target',target,'--opt','2','--jobs',a.jobs,'--results-dir',out/('graphics-'+target)]
  if target=='os9':args+=['--os9-profile','nitros9-l1','--os9-profile','nitros9-l2']
  if not run('graphics-'+target,args):return 1
 if not run('example-builds',[py,'tools/test_library_examples.py','--output',out/'example-builds','--jobs',a.jobs]):return 1
 boot=out/'console/media/l2/boot.dsk'
 if not run('example-runs',[py,'tools/execute_library_examples.py','--builds',out/'example-builds','--output',out/'example-runs','--os9-boot',boot]):return 1
 viewers=[]
 for columns in [32,40,42,51]:
  folder=out/('viewer'+str(columns));features='pmode4'if columns==32 else'columns'+str(columns)
  if not run('build-viewer'+str(columns),[py,'tools/cargo_coco.py','--manifest-path','examples/console-demo/Cargo.toml','--target','decb','--release','--console-buffer','--features',features,'--output',folder/'package']):return 1
  if not run('viewer'+str(columns),[py,'tools/test_console_example.py','--package',folder/'package','--output',folder/'execution','--columns',columns,'--bitmap','--check-text']):return 1
  viewers.append(folder/'execution')
 package=out/'viewer-os9/package'
 if not run('build-viewer-os9',[py,'tools/cargo_coco.py','--manifest-path','examples/console-demo/Cargo.toml','--target','os9','--release','--features','columns42,os9-level2','--output',package]):return 1
 if not run('viewer-os9',[py,'tools/test_console_os9_example.py','--package',package,'--output',out/'viewer-os9/execution','--os9-boot',boot]):return 1
 if not run('viewer-os9-errors',[py,'tools/test_console_os9_example.py','--package',package,'--output',out/'viewer-os9/errors','--os9-boot',boot,'--bridge-errors-only']):return 1
 if not run('stack-emulator',[py,'tools/setup_stack_profiler.py']):return 1
 if not run('layout',[py,'tools/report_console_layout.py','--artifacts',out/'console','--output',out/'layout']):return 1
 if not run('stack',[py,'tools/profile_console_stack.py','--artifacts',out/'console','--output',out/'stack']):return 1
 args=[py,'tools/report_library_validation.py','--console',out/'console','--builds',out/'example-builds','--executions',out/'example-runs','--layout',out/'layout/layout.json','--stack',out/'stack/summary.json','--kernels',out/'graphics-decb','--kernels',out/'graphics-os9','--output',out/'audit.json']
 for folder in viewers:args+=['--viewer',folder]
 if not run('audit',args):return 1
 return finish()
if __name__=='__main__':raise SystemExit(main())
