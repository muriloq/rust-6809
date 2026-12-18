#!/usr/bin/env python3
"""Execute ordinary std programs through the existing native OS-9 supervisor."""
import argparse,concurrent.futures,hashlib,json,os,shutil,subprocess,sys,traceback
from pathlib import Path
from os9 import execute_os9,PROFILES
from native_cc import compile_c,driver
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def process_arguments(vector):
 arguments=vector.get('args',[])
 if type(arguments)is not list or any(not isinstance(a,str)or not a or any(ord(c)<=32 or ord(c)>=127 or c in '\\"'for c in a)for a in arguments)or len(' '.join(arguments))>96:
  raise ValueError('OS-9 test args must be a bounded list of printable words')
 return arguments

def host_stdin(vector):
 data=bytes.fromhex(vector['stdin_hex'])
 binary=vector.get('binary_stdin',False)
 if type(binary) is not bool:raise ValueError('binary_stdin must be boolean')
 # Existing text cases adapt OS-9 CR lines to host LF. Binary transport tests
 # must receive exactly the same bytes on both platforms, including CR/NUL/FF.
 return data if binary else data.replace(b'\r',b'\n')

def validate(files,vector):
 status=files['status'];output=files['output'];errors=files.get('errors',b'')
 if files['done']!=b'DONE \r':raise TimeoutError('OS-9 std completion file missing')
 if len(status)!=6 or status[:4]!=b'EXIT':raise RuntimeError('malformed OS-9 supervisor status')
 code=int.from_bytes(status[4:],'big')
 if code>=256:raise RuntimeError('OS-9 supervisor fork/wait failed')
 result=dict(child_exit=code,completed=True,output_hex=output.hex(),stderr_hex=errors.hex())
 expected=vector.get('expected_exit',0)
 missing=[s for s in vector.get('target_output_contains',[]) if s.encode() not in output+errors]
 missing += [s for s in vector.get('stderr_contains',[]) if s.encode() not in errors]
 wrong_files=[name for name,value in vector.get('expected_files',{}).items() if files.get(name)!=bytes.fromhex(value)]
 exact=vector.get('stdout_hex')
 if code in (103,104,105,106) and code!=expected:outcome='RUNNER_ERROR'
 elif code!=expected:outcome='PANIC_OR_TRAP' if code else 'WRONG_RESULT'
 elif missing or wrong_files or (exact is not None and output!=bytes.fromhex(exact)):outcome='WRONG_RESULT'
 else:outcome='PASS'
 result.update(status=outcome,verified=outcome=='PASS',missing_output=missing,wrong_files=wrong_files)
 return result

def command(cmd,log,env=None):
 with Path(log).open('a') as out:
  out.write(repr(list(map(str,cmd)))+'\n');out.flush()
  subprocess.run(list(map(str,cmd)),stdout=out,stderr=subprocess.STDOUT,env=env,check=True)

def plan_cases(specs,opts,profiles):
 jobs=[];skipped=[]
 for spec in specs:
  levels=spec.get('os9_levels')
  if levels is not None and (type(levels)is not list or not levels or any(type(n)is not int or n<1 for n in levels) or len(set(levels))!=len(levels)):
   raise ValueError(spec['id']+': os9_levels must be a nonempty list of distinct positive integers')
 for profile in profiles:
  for spec in specs:
   for opt in opts:
    levels=spec.get('os9_levels')
    if levels is not None and PROFILES[profile]['level'] not in levels:
     skipped.append(dict(id=spec['id'],opt=opt,profile=profile,status='SKIPPED',
      reason=spec.get('os9_level_reason','case supports OS-9 levels '+', '.join(map(str,levels)))))
    else:jobs.append((spec,opt,profile))
 return jobs,skipped

def case(out,sysroot,spec,opt,profile,mutant=False):
 folder=out/profile/spec['id']/('O'+opt+('-mutant' if mutant else ''));folder.mkdir(parents=True)
 source=out/'sources'/Path(spec['source']).name
 vector=dict(spec['vectors'][0]);vector['collect_files']=['errors',*vector.get('expected_files',{})];vector['startup_prefix']='chd /dd\r';vector['reserve_std_space']=True
 row=dict(id=spec['id'],opt=opt,profile=profile,source_sha256=sha(source),support_sha256=sha(out/'sources/support.rs'),vector=vector,verified=False)
 row['rust_modules_sha256']={path:sha(ROOT/path) for path in spec.get('rust_modules',{}).values()}
 try:
  if 'heap-512' in spec['requires'] and json.loads((out/'build.json').read_text())['heap_bytes']!=512:
   row.update(status='UNSUPPORTED',detail='allocator stress requires the declared 512-byte heap');return row
  env=dict(os.environ,RUSTC_BOOTSTRAP='1',RUST_BACKTRACE='0')
  hostfolder=folder/'host-run';hostfolder.mkdir()
  from rust_adapter import build as build_adapter
  host_libraries=[];target_libraries=[];row['rust_libraries']={}
  for name,path in spec.get('rust_libraries',{}).items():
   library_source=out/'sources'/Path(path).name
   host_lib,host_info=build_adapter(name,library_source,folder/'adapters/host'/name)
   target_lib,target_info=build_adapter(name,library_source,folder/'adapters/os9'/name,sysroot)
   host_libraries+=['--extern='+name+'='+str(host_lib)];target_libraries+=['--extern='+name+'='+str(target_lib)]
   row['rust_libraries'][name]=dict(source=path,source_sha256=sha(library_source),host=host_info,target=target_info)
  command([ROOT/'.tools/bootstrap/bin/rustc','--edition=2024','-Cpanic=abort','-Copt-level='+opt,*host_libraries,source,'-o',folder/'host'],folder/'host-compile.log',env)
  for name,value in vector.get('input_files',{}).items():
   if Path(name).name!=name or name in ('','.','..'):raise ValueError('invalid host fixture filename')
   (hostfolder/name).write_bytes(bytes.fromhex(value))
  arguments=process_arguments(vector)
  host=subprocess.run([folder/'host',*arguments],input=host_stdin(vector),capture_output=True,cwd=hostfolder,env=env,timeout=30)
  (folder/'host-output').write_bytes(host.stdout);(folder/'host-errors').write_bytes(host.stderr)
  row['host_exit']=host.returncode
  if (host.returncode!=0 if vector['expected_exit']==0 else host.returncode>=0) or any(s.encode() not in host.stdout+host.stderr for s in vector['host_output_contains']):
   row.update(status='WRONG_RESULT',detail='host oracle failed');return row
  for name,value in vector.get('expected_files',{}).items():
   if not (hostfolder/name).is_file() or (hostfolder/name).read_bytes()!=bytes.fromhex(value):
    row.update(status='WRONG_RESULT',detail='host file oracle failed: '+name);return row
  row['host']='PASS'
  flags=['-DOS9_COCO3=1'] if PROFILES[profile]['machine']=='coco3' else []
  wrapper=folder/'entry.o'
  compile_c(driver('os9'),ROOT/'tests/adapters/std_os9_main.c',wrapper,'2',folder/'native.log',os9=True,extra_flags=flags)
  link=[str(wrapper),str(ROOT/'tests/adapters/os9_locations.S'),'-Wl,--wrap=main',*flags]
  row['native_probes_sha256']={p:sha(ROOT/p) for p in spec.get('native_probes',[])}
  link += [str(ROOT/p) for p in spec.get('native_probes',[])]
  link += spec.get('native_link_args',[])
  if mutant:
   c=folder/'mutant.c';c.write_text('int __wrap_coco_console_write(int fd,const void *p,unsigned n){(void)fd;(void)p;return n;}\n')
   obj=folder/'mutant.o';compile_c(driver('os9'),c,obj,'2',folder/'native.log',os9=True)
   link += [str(obj),'-Wl,--wrap=coco_console_write']
  package=folder/'package'
  if spec.get('cargo_manifest'):
   cargo=out/'cargo-source'/spec['id']/Path(spec['cargo_manifest']).name
   if sha(cargo.parent/'src/main.rs')!=row['source_sha256']:raise RuntimeError('Cargo and host test bodies differ')
   args=[sys.executable,ROOT/'tools/cargo_std.py','--manifest-path',cargo,'--output',package,'--sysroot',sysroot]
   if opt=='2':args+=['--release']
  else:args=[sys.executable,ROOT/'tools/rustc_std.py',source,'--output',package,'--sysroot',sysroot,'--opt',opt]
  args+=target_libraries
  from memory_profile import case_profile
  memory_profile=case_profile(spec,profile)
  if memory_profile:args+=['--memory-profile',memory_profile];row['memory_profile']=memory_profile
  if spec.get('freestanding'):args+=['--freestanding']
  if 'os9_stack_bytes' in spec:args+=['--os9-stack-bytes',str(spec['os9_stack_bytes'])];row['stack_budget_bytes']=spec['os9_stack_bytes']
  if 'os9_memory_request_bytes' in spec:args+=['--os9-memory-request-bytes',str(spec['os9_memory_request_bytes'])];row['memory_request_bytes']=spec['os9_memory_request_bytes']
  command([*args,*['--link-arg='+str(a) for a in link]],folder/'driver.log')
  from smoke import symbols
  if any(name not in symbols(package/'program.map') for name in spec.get('required_symbols',[])):raise RuntimeError('required native helper not selected')
  shutil.copyfile(package/'test.os9',folder/'test.os9')
  row['artifact_sha256']=sha(folder/'test.os9')
  from memory_profile import resolve
  supervisor_request=resolve(memory_profile,'os9')['supervisor_memory_request_bytes'];row['supervisor_memory_request_bytes']=supervisor_request
  common=['-mcpu=mc6809','-O2','-Wl,--gc-sections','-Wl,--defsym=__heap_size=128','-Wl,--defsym=__os9_mem_request='+str(supervisor_request)]
  if arguments:common+=['-DOS9_TEST_PARAMS="'+' '.join(arguments)+'"']
  command([driver('os9'),*common,ROOT/'runtime/os9_supervisor.c',ROOT/'runtime/os9_supervisor.S','-o',folder/'runner.os9'],folder/'supervisor.log')
  command([driver('os9'),*common,'-DOS9_EMULATOR_COMPLETE=1',ROOT/'runtime/os9_completion.c','-o',folder/'finish.os9'],folder/'supervisor.log')
  row['supervisor_sha256']=sha(folder/'runner.os9')
  modules=[ROOT/'.sources/mc6809/lib/clang/24/lib/mc6809-unknown-os9/FPO9'] if vector.get('fpo9',True) else []
  results=execute_os9(folder,[vector],profile=profile,validator=validate,additional_modules=modules)
  row.update(results[0]);row['profile']=profile
  if mutant:
   row['negative_control']=row['status']=='WRONG_RESULT' and row.get('child_exit')==0 and row.get('completed') and bool(row.get('missing_output'))
 except subprocess.CalledProcessError:
  detail=folder/'package/build-status.json'
  stage=json.loads(detail.read_text())['status'] if detail.exists() else 'COMPILE_FAIL'
  row.update(status=stage if stage in ('COMPILE_FAIL','ASSEMBLE_OR_LINK_FAIL') else 'RUNNER_ERROR',detail=traceback.format_exc())
 except Exception as e:
  row.update(status=getattr(e,'status','TIMEOUT' if isinstance(e,(TimeoutError,subprocess.TimeoutExpired)) else 'RUNNER_ERROR'),detail=traceback.format_exc())
 finally:
  (folder/'result.json').write_text(json.dumps(row,indent=2)+'\n');print(profile,spec['id'],'O'+opt,row.get('status'),flush=True)
 return row

def resume(out,specs,jobs,skipped,args):
 # Global input/snapshot mismatches abort the audit; only damaged or missing
 # individual executions may be rerun. Partial evidence never gets PASS.
 if json.loads((out/'cases.json').read_text())!=specs:raise ValueError('resume case manifest changed')
 manifest=json.loads((out/'build.json').read_text())
 if manifest['requested_profiles']!=args.profile or manifest['requested_opts']!=args.opt:raise ValueError('resume matrix changed')
 candidates=[];negatives=[]
 for path in out.glob('*/*/O*/result.json'):
  if path.parent.name not in ('O0','O2','O2-mutant'):continue
  try:row=json.loads(path.read_text())
  except (ValueError,OSError):continue
  if row.get('negative_control'):negatives.append(row)
  elif row.get('verified')and row.get('status')=='PASS':candidates.append(row)
 candidate=out/'resume-candidates.json';candidate.write_text(json.dumps(dict(status='PARTIAL',results=candidates,negative_controls=negatives)))
 audit=out/'resume-audit.json'
 subprocess.run([sys.executable,str(ROOT/'tools/report_std_os9.py'),str(out),'--output',str(audit),'--summary',str(candidate),'--partial'],check=True)
 proof=json.loads(audit.read_text());valid={(r['id'],r['opt'],r['profile'],r['negative_control'])for r in proof['checks']}
 cached={(r['id'],r['opt'],r['profile'],bool(r.get('negative_control'))):r for r in candidates+negatives}
 print('resume:',len(valid),'executions re-audited;',len(proof['invalid']),'damaged records will be rerun',flush=True)
 (out/'summary.json').write_text(json.dumps(dict(status='RUNNING',resumed=True,results=[],negative_controls=[],skipped=skipped),indent=2)+'\n')
 original=case
 def run(spec,opt,profile,mutant=False):
  key=(spec['id'],opt,profile,mutant)
  if key in valid:return cached[key]
  from campaign import archive
  archive(out/profile/spec['id']/('O'+opt+('-mutant'if mutant else'')))
  return original(out,out/'sysroot',spec,opt,profile,mutant)
 with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs)as pool:rows=list(pool.map(lambda job:run(*job),jobs))
 control=next(s for s in json.loads((ROOT/'tests/std/os9.json').read_text())if s['id']=='main_vec')
 active_profiles={profile for _,_,profile in jobs}
 negatives=[run(control,'2',profile,True)for profile in args.profile if profile in active_profiles]
 status='PASS'if all(r.get('verified')and r.get('host')=='PASS'for r in rows)and all(r.get('negative_control')for r in negatives)else'FAIL'
 (out/'summary.json').write_text(json.dumps(dict(status=status,results=rows,negative_controls=negatives,skipped=skipped,resumed=True,reused_executions=len(valid)),indent=2)+'\n')
 return 0 if status=='PASS'else 1

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--manifest',type=Path,default=ROOT/'tests/std/os9.json');p.add_argument('--sysroot',type=Path,default=ROOT/'build/std-os9/sysroot');p.add_argument('--profile',choices=list(PROFILES),nargs='+',default=['nitros9-l2']);p.add_argument('--cases',nargs='+');p.add_argument('--opt',nargs='+',choices=['0','2'],default=['0','2']);p.add_argument('--jobs',type=int,default=4);p.add_argument('--resume',action='store_true');args=p.parse_args()
 if any(not PROFILES[n]['available'] for n in args.profile):p.error('UNSUPPORTED: selected OS-9 profile has no supported boot disk')
 specs=json.loads(args.manifest.read_text());known={c['id']:c for c in specs}
 controls={c['id']:c for c in json.loads((ROOT/'tests/std/os9.json').read_text())}
 if args.cases:
  if set(args.cases)-known.keys():p.error('unknown OS-9 std case')
  specs=[known[n] for n in args.cases]
 try:jobs,skipped=plan_cases(specs,args.opt,args.profile)
 except ValueError as error:p.error(str(error))
 out=args.output.resolve()
 if out.exists():
  if args.resume:return resume(out,specs,jobs,skipped,args)
  p.error('use a fresh output directory')
 if not jobs:
  out.mkdir(parents=True)
  (out/'cases.json').write_text(json.dumps(specs,indent=2)+'\n')
  (out/'build.json').write_text(json.dumps(dict(execution='NOT_RUN',requested_profiles=args.profile,requested_opts=args.opt,
   case_manifest_sources={str(args.manifest.resolve()):sha(args.manifest)},runner_sha256=sha(__file__)),indent=2)+'\n')
  (out/'summary.json').write_text(json.dumps(dict(status='SKIPPED',results=[],negative_controls=[],skipped=skipped),indent=2)+'\n')
  print('SKIPPED:',len(skipped),'configurations excluded by OS-9 level',flush=True)
  return 0
 out.mkdir(parents=True);(out/'sources').mkdir()
 active_ids={spec['id']for spec,_,_ in jobs}
 for spec in specs:
  if spec['id']not in active_ids:continue
  shutil.copyfile(ROOT/spec['source'],out/'sources'/Path(spec['source']).name)
  for path in spec.get('rust_libraries',{}).values():shutil.copyfile(ROOT/path,out/'sources'/Path(path).name)
  for filename,path in spec.get('rust_modules',{}).items():
   if Path(filename).name!=filename or filename in ('support.rs','main_vec.rs',Path(spec['source']).name):p.error('Rust adapter must have a distinct flat filename')
   dest=out/'sources'/filename
   if dest.exists() and sha(dest)!=sha(ROOT/path):p.error('conflicting Rust adapter snapshots')
   shutil.copyfile(ROOT/path,dest)
  if spec.get('cargo_manifest'):
   shutil.copytree((ROOT/spec['cargo_manifest']).parent,out/'cargo-source'/spec['id'],ignore=shutil.ignore_patterns('target'))
 shutil.copyfile(ROOT/'tests/std/main_vec.rs',out/'sources/main_vec.rs');shutil.copyfile(ROOT/'tests/std/support.rs',out/'sources/support.rs')
 sysroot=out/'sysroot';shutil.copytree(args.sysroot.resolve(),sysroot)
 manifest=json.loads((args.sysroot.resolve().parent/'build.json').read_text())
 if manifest.get('platform')!='os9':p.error('requires the OS-9 std sysroot')
 manifest['snapshot_sha256']={str(f.relative_to(sysroot)):sha(f) for f in sysroot.rglob('*') if f.is_file()}
 manifest['requested_profiles']=args.profile;manifest['requested_opts']=args.opt
 manifest['case_manifest_sources']={str(args.manifest.resolve()):sha(args.manifest)}
 tracked=[Path(__file__),ROOT/'tools/report_std_os9.py',ROOT/'tools/rust_adapter.py',ROOT/'tools/memory_profile.py',ROOT/'targets/memory-profiles.json',ROOT/'tools/os9.py',ROOT/'tools/native_cc.py',ROOT/'tools/clang_coco.py',ROOT/'tools/cargo_std.py',ROOT/'tests/adapters/std_os9_main.c',ROOT/'tests/adapters/os9_locations.S',ROOT/'runtime/os9_supervisor.c',ROOT/'runtime/os9_supervisor.S',ROOT/'runtime/os9_completion.c',ROOT/'tests/std/support.rs',ROOT/'tests/std/os9.json',ROOT/'.sources/mc6809/lib/clang/24/lib/mc6809-unknown-os9/FPO9']
 if any('keyboard_protocol' in v for s in specs for v in s['vectors']):
  tracked += [ROOT/'tools/os9_input.py',ROOT/'tools/setup_input_devices.py',ROOT/'patches/xroar-input-devices.patch']
 manifest['execution_sources_sha256']={str(f.relative_to(ROOT)):sha(f) for f in tracked}
 (out/'build.json').write_text(json.dumps(manifest,indent=2)+'\n');(out/'cases.json').write_text(json.dumps(specs,indent=2)+'\n')
 with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:rows=list(pool.map(lambda j:case(out,sysroot,*j),jobs))
 active_profiles={profile for _,_,profile in jobs}
 negatives=[case(out,sysroot,controls['main_vec'],'2',profile,mutant=True) for profile in args.profile if profile in active_profiles]
 status='PASS' if all(r.get('verified') and r.get('host')=='PASS' for r in rows) and all(r.get('negative_control') for r in negatives) else 'FAIL'
 (out/'summary.json').write_text(json.dumps(dict(status=status,results=rows,negative_controls=negatives,skipped=skipped),indent=2)+'\n')
 return 0 if status=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
