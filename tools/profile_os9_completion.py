#!/usr/bin/env python3
"""Read-only completion timing for the existing std cwd regression.

Each short sampling interval accounts for the wrapping master-event counter.
This is whole emulated-run time, not 6809 instruction cycles.
"""
from pathlib import Path
import argparse,hashlib,json,os,shutil,sys,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from os9 import execute_os9
from test_std_os9 import validate
from bench_measure import ticks
p=argparse.ArgumentParser('Measure completion of retained cwd binaries without memory/register writes');p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
os.environ['OS9_COMPLETION_TRAP']='0'
spec=next(s for s in json.loads((ROOT/'tests/std/os9_services.json').read_text())if s['id']=='os9_cwd')
results=[]
for profile in ['tandy-l2','tandy-windowing']:
 folder=out/profile;folder.mkdir()
 original=a.run.resolve()/profile/'os9_cwd/O0'
 recorded=json.loads((original/'result.json').read_text())
 if recorded.get('host')!='PASS'or hashlib.sha256((original/'test.os9').read_bytes()).hexdigest()!=recorded['artifact_sha256']:raise RuntimeError('unverified or changed retained binary')
 for name in ['test.os9','runner.os9','finish.os9']:shutil.copyfile(original/name,folder/name)
 vector=dict(spec['vectors'][0],simulated_seconds=480,collect_files=['errors','CWD.BIN'],startup_prefix='chd /dd\r',reserve_std_space=True)
 def observer(remote):
  remote.command('Z3,ff7e,1');last=ticks(remote);total=0;samples=0;started=time.monotonic()
  while True:
   if time.monotonic()-started>55:raise TimeoutError('completion sampling watchdog')
   remote.sock.settimeout(.2)
   try:signal=remote.command('c')
   except TimeoutError:
    remote.sock.sendall(b'\x03');remote.sock.settimeout(10);signal=remote.response()
   remote.sock.settimeout(10)
   now=ticks(remote);total+=(now-last)&0xffffffff;last=now;samples+=1
   if signal=='S05':break
   if signal not in ['S02','S05']:raise RuntimeError(signal)
  remote.command('z3,ff7e,1')
  result=dict(master_ticks=total,simulated_seconds=total/14318180,samples=samples,completion_pc=remote.registers()['pc'])
  (folder/'completion-timing.json').write_text(json.dumps(result,indent=2)+'\n');return result
 result=execute_os9(folder,[vector],profile=profile,validator=validate,observer=observer)[0]
 if not result.get('verified'):raise RuntimeError(result)
 results.append(dict(profile=profile,**result['resources'],verified_completion=True))
(out/'summary.json').write_text(json.dumps(dict(status='PASS',scope='Unmodified O0 executables; read-only FF7E completion watchpoint with periodic counter sampling; no RAM/register/result writes',measurements=results),indent=2)+'\n')
print(results)
