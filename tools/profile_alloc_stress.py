#!/usr/bin/env python3
"""Observe the same verified binaries using existing XRoar stack/heap probes."""
import argparse,json,os,shutil
import hashlib
import concurrent.futures
import traceback
from alloc_stack_frames import reservations
from pathlib import Path
from coco import RunnerError
from profile_std_memory import observer,l1_observer,calibration,BINARY
from report_results import sections
from smoke import execute
from os9 import execute_os9
from test_no_std import ROOT,sha


def check_limits(rows,limits):
 for row in rows:
  key=row['profile']+'/'+row['id']+'/O'+row['opt']
  if key not in limits:raise ValueError('missing resource limit '+key)
  for name in ['code_bytes','static_ram_bytes','peak_stack_bytes','peak_heap_bytes']:
   if row[name]>limits[key][name]:raise ValueError(key+' exceeded '+name+': '+str(row[name])+' > '+str(limits[key][name]))


def profile_vectors(spec):
 return list(spec.get('target_vectors',spec['vectors']))


def check_vector_coverage(row,spec):
 expected=profile_vectors(spec)
 if row['measured_inputs']!=[v['input']for v in expected]or len(row['samples'])!=len(expected):raise ValueError('incomplete measured vector coverage')
 for actual,want in zip(row['samples'],expected):
  if actual['input']!=want['input']or actual['expected']!=want['expected']or actual['status']!='PASS'or not actual['verified']:raise ValueError('unverified measured vector')


def module_bounds(remote,pc,module):
 for base in range(pc&~255,255,-256):
  if remote.read(base,13)==module[:13] and base+13<=pc<base+len(module)-3:
   if remote.read(base,len(module))!=module:raise RunnerError('loaded module differs from verified binary')
   return base+13,base+len(module)-3
 raise RunnerError('profiled module header/range not found')


def l2_observer(remote,module):
 from bench_measure import monitor
 from profile_std_memory import unpack
 if monitor(remote,'stack version')!='coco-stack-v1':raise RunnerError('wrong observer protocol')
 if remote.command('Z2,ff7d,1')!='OK':raise RunnerError('resource watchpoint unavailable')
 def marker(value):
  if remote.command('c')!='S05' or remote.registers()['a']!=value:raise RunnerError('resource marker missing')
  return remote.registers()
 begin=marker(0x5a);address=begin['x'];top=begin['s']+2
 if begin['u']!=0 or not begin['init']&1:raise RunnerError('L2 probe is outside user task entry')
 initial=unpack(remote.read(address,20))[0]
 lo,hi=module_bounds(remote,begin['pc'],module)
 bank=begin['page'].to_bytes(16,'big')[8]&63
 filt=(remote.regs['init'][0],remote.regs['page'][0],bank)
 if monitor(remote,f'stack start 0 {top:x} '+' '.join(map(str,filt))):raise RunnerError('stack start rejected')
 if monitor(remote,f'stack code {lo:x} {hi:x}'):raise RunnerError('module filter rejected')
 end=marker(0x5b);raw=list(map(int,monitor(remote,'stack stop').split()))
 if len(raw)!=4 or raw[3] or not raw[2] or not 0<=raw[0]<=raw[1]<=top:raise RunnerError('invalid module-filtered stack packet: '+str(raw))
 ready=marker(0x5c);packet=remote.read(address,20);before,final=unpack(packet)
 if before!=initial or ready['x']!=address or begin['s']!=end['s']:raise RunnerError('stack/packet changed')
 if not final['live']<=final['peak']<=final['capacity']:raise RunnerError('invalid heap packet')
 if remote.command('z2,ff7d,1')!='OK':raise RunnerError('watchpoint removal failed')
 return dict(caller_sp=top,minimum_sp=raw[0],maximum_sp=raw[1],peak_stack_bytes=top-raw[0],observed_instructions=raw[2],mmu_filter=filt,
  heap_before=before,heap_after=final,heap_packet_hex=packet.hex(),observer_packet=' '.join(map(str,raw)),entry_registers=begin,return_registers=end,
  executable_range=[lo,hi],loaded_module_sha256=hashlib.sha256(module).hexdigest())


def measure(record,spec,out,firmware=None):
 source=Path(record['evidence']);profile=record['profile'];target='decb'if profile=='hdbdos'else'os9'
 folder=out/profile/record['id']/('O'+record['opt']);folder.mkdir(parents=True)
 binary=source/('test.bin'if target=='decb'else'test.os9')
 if sha(binary)!=record['binary_sha256']:raise ValueError('profiled binary changed')
 for p in source.iterdir():
  if p.suffix in ['.os9','.map']:shutil.copyfile(p,folder/p.name)
 vectors=profile_vectors(spec)
 watch=l1_observer if profile=='nitros9-l1'else (lambda r:l2_observer(r,binary.read_bytes()))if profile=='nitros9-l2'else observer
 def observe(remote):
  result=watch(remote)
  result['scope']='rust_entry call/return including Rust allocator/helpers; excludes CRT and profiler. OS-9 kernel/IRQ/other-process frames excluded by existing code/MMU filters.'
  return result
 if target=='decb':
  if firmware is None:raise ValueError('HDB-DOS firmware required')
  rows=execute(folder,vectors,kind='decb',artifact=source/'test.dsk',storage=firmware,observer=observe)
 else:rows=execute_os9(folder,vectors,profile=profile,observer=observe)
 if len(rows)!=len(vectors) or any(r['status']!='PASS'or not r['verified']or 'resources'not in r for r in rows):
  (folder/'failure.json').write_text(json.dumps(rows,indent=2)+'\n');raise RunnerError('unverified profiled execution '+str(folder))
 sec=sections(source/'program.map')
 if not sec.get('.text') or not sec.get('.bss'):raise RunnerError('missing linked code/static RAM sections')
 resources=[r['resources']for r in rows]
 for r in resources:
  if r['heap_after']['live']!=0:raise RunnerError('profiled Rust allocation leaked')
 record_out=dict(id=record['id'],profile=profile,opt=record['opt'],binary_sha256=record['binary_sha256'],
  code_bytes=sec.get('.text',0)+sec.get('.rodata',0),text_bytes=sec.get('.text',0),read_only_bytes=sec.get('.rodata',0),static_ram_bytes=sum(sec.get(n,0)for n in ['.bss','.data','.dp','.dp.bss','.dp.data']),
  binary_file_bytes=binary.stat().st_size,peak_stack_bytes=max(r['peak_stack_bytes']for r in resources),
  peak_heap_bytes=max(r['heap_after']['peak']for r in resources),
  allocations=max(r['heap_after']['allocations']for r in resources),failures=max(r['heap_after']['failures']for r in resources),
  measured_inputs=[v['input']for v in vectors],samples=rows,
  prologue_frames=reservations((source/'regression.s').read_text()),
  scope='All explicit vectors per binary; peaks are bounded measurements, not universal worst-case bounds. Arena capacity is included in static RAM; do not add heap peak again.')
 check_vector_coverage(record_out,spec)
 (folder/'resources.json').write_text(json.dumps(record_out,indent=2)+'\n');return record_out


def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--evidence',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--limits',type=Path);p.add_argument('--jobs',type=int,default=4);a=p.parse_args()
 if a.jobs<1:p.error('positive jobs required')
 out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);os.environ['XROAR']=str(BINARY)
 evidence=json.loads(a.evidence.read_text())
 llvm_library=Path(os.environ.get('COCO_LLVM_LIBRARY',ROOT/'build/llvm/lib/libLLVM.so.24.0git')).resolve()
 if not evidence['cases']or evidence['status']!='PASS'or evidence['llvm_sha256']!=sha(llvm_library):raise ValueError('unverified compiler evidence')
 specs={s['id']:s for s in json.loads((ROOT/'tests/alloc_stress.json').read_text())}
 for c in evidence['cases']:
  if c['id'].startswith('alloc_generated_'):
   manifest=Path(c['evidence']).parents[3]/'cases.json'
   specs.update({s['id']:s for s in json.loads(manifest.read_text())})
 from hdbdos import firmware as build_firmware
 firmware=build_firmware(out/'firmware')
 report=dict(status='RUNNING',calibration=calibration(out),observer_sha256=sha(BINARY),results=[])
 try:
  def worker(r):return measure(r,specs[r['id']],out,firmware)
  with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs)as pool:
   for result in pool.map(worker,evidence['cases']):
    report['results'].append(result)
    (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print(result['profile'],result['id'],'O'+result['opt'],result['peak_stack_bytes'],result['peak_heap_bytes'],flush=True)
 except Exception:
  report.update(status='FAIL',detail=traceback.format_exc());(out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');raise
 if a.limits:check_limits(report['results'],json.loads(a.limits.read_text()))
 report['status']='PASS';report['limits_checked']=str(a.limits)if a.limits else None
 (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
