"""Persistent stage checkpoints; resume only identical inputs and output bytes."""
import fcntl,hashlib,json,os,shutil,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb')as stream:
  for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
 return h.hexdigest()
def inputs():
 run=subprocess.run(['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=ROOT,capture_output=True)
 paths=[ROOT/os.fsdecode(p)for p in run.stdout.split(b'\0')if p]if run.returncode==0 else[p for name in ['tools','runtime','crates','tests','targets','patches','docs']for p in (ROOT/name).rglob('*')if p.is_file()and'__pycache__'not in p.parts and'target'not in p.parts]
 for tree in ['.sources/rust/library','.sources/mc6809/lib','.tools/bootstrap/bin','.tools/bootstrap/lib']:
  paths.extend(p for p in (ROOT/tree).rglob('*')if p.is_file())
 for pattern in ['build/llvm/lib/*.so*','build/rust/host/stage1/lib/*.so*']:
  paths.extend(ROOT.glob(pattern))
 paths.extend(ROOT/p for p in ['build/rust/host/stage1/bin/rustc','build/llvm/bin/clang','.sources/mc6809/bin/ld.lld'])
 files={str(p.relative_to(ROOT)):sha(p)for p in sorted(set(paths))if p.is_file()}
 env={k:os.environ.get(k,'')for k in ['RUSTFLAGS','RUSTDOCFLAGS','CARGO_ENCODED_RUSTFLAGS','COCO_LLVM_LIBRARY']}
 head=subprocess.run(['git','rev-parse','HEAD'],cwd=ROOT,capture_output=True,text=True)
 return dict(head=head.stdout.strip()if head.returncode==0 else None,files=files,environment_sha256=hashlib.sha256(json.dumps(env,sort_keys=True).encode()).hexdigest())
def archive(path):
 path=Path(path)
 if not path.exists():return
 index=1
 while path.with_name(path.name+'.interrupted-'+str(index)).exists():index+=1
 path.rename(path.with_name(path.name+'.interrupted-'+str(index)))
def output_files(command):
 args=list(map(str,command));paths=[]
 if '--output'in args:paths.append(Path(args[args.index('--output')+1]))
 elif '--results-dir'in args:paths.append(Path(args[args.index('--results-dir')+1]))
 elif any(Path(a).name=='build_std.py'for a in args):
  platform=args[args.index('--platform')+1]if'--platform'in args else'decb'
  paths.append(ROOT/('build/std-os9'if platform=='os9'else'build/std'))
 files=[]
 for path in paths:
  if path.is_dir():files.extend(p for p in path.rglob('*')if p.is_file()and not p.name.endswith('.lock'))
  elif path.is_file():files.append(path)
 return {str(p.resolve()):sha(p)for p in files}
class Journal:
 def __del__(self):
  lock=getattr(self,'lock',None)
  if lock is not None:lock.close()
 def __init__(self,out,resume=False,**metadata):
  self.out=Path(out).resolve();exists=self.out.exists()
  if exists and not resume:raise ValueError('fresh output directory required; use --resume for identical inputs')
  self.out.mkdir(parents=True,exist_ok=True)
  self.lock=(self.out/'.campaign.lock').open('a')
  try:fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:raise RuntimeError('campaign already running: '+str(self.out))
  self.path=self.out/'summary.json';old=json.loads(self.path.read_text())if self.path.exists()else{}
  fingerprint=inputs()
  if resume and exists and old.get('inputs')!=fingerprint:raise ValueError('campaign inputs changed; use a fresh output directory')
  self.old={s['name']:s for s in old.get('stages',[])};self.resume=resume
  self.report=dict(metadata,status='RUNNING',inputs=fingerprint,stages=[]);self.save()
 def save(self):
  temporary=self.path.with_suffix('.json.tmp');temporary.write_text(json.dumps(self.report,indent=2)+'\n');temporary.replace(self.path)
 def stage(self,name,command,env=None,timeout=None,dependencies=()):
  command=list(map(str,command));cached=self.old.get(name)
  key=lambda args:[a for a in args if a!='--resume']
  states={r['name']:r['status']for r in self.report['stages']}
  dependencies_pass=all(states.get(n)=='PASS'for n in dependencies)
  if dependencies_pass and self.resume and cached and cached['status']=='PASS'and key(cached['command'])==key(command):
   files=cached.get('output_sha256',{});log=self.out/(name+'.log')
   if log.exists()and cached.get('log_sha256')==sha(log)and all(Path(p).is_file()and sha(p)==h for p,h in files.items()):
    row=dict(cached,reused=True);self.report['stages'].append(row);self.save();print(name,'PASS (verified checkpoint)',flush=True);return True
  row=dict(name=name,command=command,status='RUNNING');self.report['stages'].append(row);self.save()
  if not dependencies_pass:row.update(status='BLOCKED');self.save();return False
  log=self.out/(name+'.log');archive(log)
  # Partial OS-9 matrices have their own per-case evidence audit. Other
  # interrupted stages retain their original directory before a fresh run.
  actual=list(command)
  if '--output'in command:
   dest=Path(command[command.index('--output')+1])
   resumable=any(Path(a).name in ['ci.py','qualify_std_release.py','test_std_os9.py']for a in command)
   if dest.is_dir():
    if self.resume and resumable:actual+=[]if'--resume'in actual else['--resume']
    elif not cached or cached['status']!='PASS' or self.resume:archive(dest)
  start=time.monotonic()
  try:
   with log.open('w')as stream:run=subprocess.run(actual,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=timeout)
   row.update(status='PASS'if run.returncode==0 else'FAIL',returncode=run.returncode)
  except subprocess.TimeoutExpired:row.update(status='TIMEOUT')
  except BaseException:
   row.update(status='INTERRUPTED',wall_seconds=time.monotonic()-start);self.report['status']='INTERRUPTED';self.save();raise
  row.update(wall_seconds=time.monotonic()-start,log_sha256=sha(log),output_sha256=output_files(command)if row['status']=='PASS'else{})
  if actual!=command:row['executed_command']=actual
  self.save();print(name,row['status'],flush=True);return row['status']=='PASS'
 def finish(self):
  self.report['status']='PASS'if all(s['status']=='PASS'for s in self.report['stages'])else'FAIL';self.save();return self.report['status']=='PASS'
