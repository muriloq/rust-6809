#!/usr/bin/env python3
"""Extract an SDK, install pinned dependencies, rebuild and execute its examples."""
import argparse,json,os,re,shutil,subprocess,sys,tarfile,time
from pathlib import Path
from package_release import sha
from smoke import ROOT
from execute_library_examples import decb_product
from test_product_entries import os9_product,screen_product
from test_console_os9_example import check as os9_viewer
from test_console_example import check as basic_viewer

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--archive',type=Path,required=True);p.add_argument('--runtime-archive',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--boot-disk',type=Path,required=True);p.add_argument('--jobs',type=int,default=4);a=p.parse_args()
 out=a.output.resolve()
 if out.exists():p.error('fresh output directory required')
 out.mkdir(parents=True);stages=[]
 with tarfile.open(a.archive)as tar:
  for member in tar.getmembers():
   if member.name.startswith('/')or'..'in Path(member.name).parts:raise RuntimeError('unsafe SDK archive')
  tar.extractall(out)
 roots=[p for p in out.iterdir()if p.is_dir()];assert len(roots)==1
 sdk=roots[0];manifest=json.loads((sdk/'SDK-MANIFEST.json').read_text())
 for name,digest in manifest['files_sha256'].items():
  if sha(sdk/name)!=digest:raise RuntimeError('SDK checksum mismatch: '+name)
 if (sdk/'.sources/mc6809').exists():raise RuntimeError('native runtime was bundled')
 env={k:v for k,v in os.environ.items()if not k.startswith(('COCO_','CARGO_','RUST'))and k!='LD_LIBRARY_PATH'}
 env['CARGO_NET_OFFLINE']='true'
 if not shutil.which('bwrap'):raise RuntimeError('SDK isolation checks require bubblewrap (bwrap)')
 container='/tmp/rust-coco-sdk-check';runtime='/tmp/rust-coco-native-runtime.tar.xz'
 def isolated(args):
  def mapped(arg):
   arg=str(arg)
   if arg==str(a.runtime_archive.resolve()):return runtime
   if arg==str(out)or arg.startswith(str(out)+os.sep):return container+arg[len(str(out)):]
   return arg
  return ['bwrap','--die-with-parent','--ro-bind','/','/','--proc','/proc','--dev','/dev',
   '--tmpfs','/tmp','--bind',str(out),container,'--ro-bind',str(a.runtime_archive.resolve()),runtime,
   '--tmpfs',str(ROOT),'--unshare-net','--unshare-pid','--chdir',container+'/'+sdk.name,'--',*map(mapped,args)]

 def stage(name,args):
  start=time.monotonic()
  with (out/(name+'.log')).open('w')as log:r=subprocess.run(isolated(args),cwd=sdk,env=env,stdout=log,stderr=subprocess.STDOUT)
  row=dict(name=name,status='PASS'if r.returncode==0 else'FAIL',wall_seconds=time.monotonic()-start);stages.append(row)
  (out/'summary.json').write_text(json.dumps(dict(status='RUNNING'if all(s['status']=='PASS'for s in stages)else'FAIL',commit=manifest['commit'],stages=stages),indent=2)+'\n');print(name,row['status'],flush=True)
  if r.returncode:raise RuntimeError(name+' failed')
 stage('install-runtime',[sdk/'rust-coco','install-runtime','--archive',a.runtime_archive.resolve(),'--jobs',a.jobs])
 stage('doctor',[sdk/'rust-coco','doctor'])
 ldpath=os.pathsep.join(container+'/'+sdk.name+'/'+p for p in ['build/llvm/lib','build/rust/host/stage1/lib','.tools/bootstrap/lib'])
 dynamic={}
 for rel in ['build/rust/host/stage1/bin/rustc','build/llvm/bin/clang','.tools/bootstrap/bin/cargo']:
  text=subprocess.check_output(isolated(['env','LD_LIBRARY_PATH='+ldpath,'ldd',sdk/rel]),env=env,text=True);dynamic[rel]=text
  for filename in re.findall(r'=>\s+(/\S+)',text):
   path=Path(filename).resolve()
   if path.is_relative_to(ROOT):raise RuntimeError('SDK loaded an original-tree library: '+filename)
 (out/'dynamic-libraries.json').write_text(json.dumps(dynamic,indent=2)+'\n')
 packages={}
 for name,example,target,features,extra in [('io-basic','runtime-io','decb','',[]),('io-os9','runtime-io','os9','',[]),('console-basic','console','decb','columns42',['--console-buffer']),('console-os9','console','os9','columns42,os9-level2',[]),('all-ram','all-ram','decb','',['--all-ram'])]:
  package=out/name;args=[sdk/'rust-coco','build','--manifest-path','examples/'+example+'/Cargo.toml','--target',target,'--release','--output',package,*extra]
  if features:args+=['--features',features]
  stage(name,args);packages[name]=package
 stage('std-build',[sdk/'rust-coco','prepare-std','--platform','decb'])
 stage('std-hello',[sdk/'rust-coco','std','--manifest-path','examples/std-hello/Cargo.toml','--release','--output',out/'std-hello'])
 executions=[];os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
 for name in ['io-basic','all-ram']:
  folder=out/(name+'-execution');folder.mkdir();executions.append(dict(case=name,**decb_product(out/name,folder,False)))
 folder=out/'std-hello-execution';folder.mkdir();executions.append(dict(case='std-hello',**screen_product(folder,out/'std-hello','decb',screen=bytes(b&63 for b in b'[1, 2, 3]'),scan_screen=True)))
 for name in ['io-os9']:
  folder=out/(name+'-execution');folder.mkdir();executions.append(dict(case=name,**os9_product(folder,packages[name],expected=0,boot_disk=a.boot_disk.resolve())))
 executions.append(dict(case='console-basic',**basic_viewer(packages['console-basic'],out/'console-basic-execution',42,bitmap=True,check_text=True)))
 executions.append(dict(case='console-os9',**os9_viewer(packages['console-os9'],out/'console-os9-execution',a.boot_disk.resolve(),42)))
 report=dict(status='PASS',commit=manifest['commit'],archive_sha256=sha(a.archive),stages=stages,executions=executions,scope='SDK builds in bubblewrap with original repository hidden and network disabled; pinned native dependency supplied explicitly; emulator execution outside namespace; physical hardware NOT_RUN')
 (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');return 0
if __name__=='__main__':
 try:raise SystemExit(main())
 except Exception as error:
  if '--output'in sys.argv:
   folder=Path(sys.argv[sys.argv.index('--output')+1]);path=folder/'summary.json'
   if folder.exists():
    report=json.loads(path.read_text())if path.exists()else{}
    report.update(status='FAIL',error=str(error));path.write_text(json.dumps(report,indent=2)+'\n')
  raise
