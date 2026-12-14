#!/usr/bin/env python3
"""Audit observer/heap packets plus ordinary completion; export memory CSV/JSON."""
import argparse,csv,hashlib,json
from pathlib import Path
from profile_std_memory import unpack,BINARY
from test_std_os9 import validate
from os9 import validate_locations
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(condition,message):
 if not condition:raise SystemExit(message)

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('run',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 run=a.run.resolve();report=json.loads((run/'summary.json').read_text());require(report['status']=='PASS','memory campaign failed')
 cal=report['calibration'];require(cal['status']=='PASS' and cal['observer_peak_bytes']==135 and cal['binary_sha256']==sha(BINARY),'observer calibration/binary changed')
 require([r['cycles'] for r in cal['clock_controls']['records'][:3]]==[7,25,77],'timing controls failed')
 for path,digest in report['observer_sources_sha256'].items():require(sha(ROOT/path)==digest,'observer source changed: '+path)
 specs={name:{s['id']:s for s in json.loads((ROOT/('tests/std/cases.json' if name=='decb' else 'tests/std/os9.json')).read_text())} for name in ['decb','os9']}
 requested=report['requested']
 if requested.get('manifest'):specs['os9']={s['id']:s for s in json.loads(Path(requested['manifest']).read_text())}
 expected={(p,n,o) for p in requested['profiles'] for n in requested['cases'] for o in requested['opts']}
 require({(r['profile'],r['id'],r['opt']) for r in report['results']}==expected,'requested measurement matrix incomplete')
 seen=set();rows=[]
 for r in report['results']:
  key=(r['profile'],r['id'],r['opt']);require(key not in seen,'duplicate measurement');seen.add(key)
  require(r.get('verified') and r['status']=='PASS','unverified resource measurement')
  platform='decb' if r['profile']=='decb' else 'os9';f=run/r['profile']/r['id']/('O'+r['opt']);spec=specs[platform][r['id']]
  from rust_adapter import audit as audit_adapter
  for name,path in spec.get('rust_libraries',{}).items():
   info=dict(r['rust_libraries'][name]);require(info.pop('original_source')==path,'resource adapter origin changed')
   require(sha(f/Path(path).name)==sha(ROOT/path),'resource adapter source changed')
   audit_adapter(info,f/'adapters'/name,f/Path(path).name,'os9')
  require(sha(ROOT/spec['source'])==r['source_sha256']==sha(f/Path(spec['source']).name),'test body changed')
  require(sha(f/('package/test.bin' if platform=='decb' else 'package/test.os9'))==r['artifact_sha256'],'instrumented binary changed')
  m=r['resources'];before,after=unpack(bytes.fromhex(m['heap_packet_hex']));require([before,after]==[m['heap_before'],m['heap_after']],'heap packet differs from reported metrics')
  heap_measured=r.get('heap_measured',True)
  require(heap_measured==requested.get('heap_measured',True),'heap measurement mode changed')
  if not heap_measured:require(bytes.fromhex(m['heap_packet_hex'])==bytes(20),'stack-only envelope changed')
  minimum,maximum,samples,bad=map(int,m['observer_packet'].split())
  require(not bad and samples>0 and (minimum,maximum,samples)==(m['minimum_sp'],m['maximum_sp'],m['observed_instructions']),'stack packet differs')
  require(m['caller_sp']-minimum==m['peak_stack_bytes'] and maximum<=m['caller_sp'],'invalid stack interval')
  require(after['live']<=after['peak']<=after['capacity'],'invalid arena peak')
  if r['id']=='resource_witness':require(m['peak_stack_bytes']>=1028 and (not heap_measured or after==dict(capacity=512,live=0,peak=48,allocations=2,failures=0)),'known live frames/allocations were not measured')
  if platform=='os9':
   work=f/'vector-001';v=spec['vectors'][0];names=['output','status','done','locations','errors',*v.get('expected_files',{})]
   files={n:(work/n).read_bytes() for n in names if (work/n).is_file()}
   require(validate(files,v)['verified'],'OS-9 logical oracle failed');validate_locations(files['locations'],1 if r['profile']=='nitros9-l1' else 2)
  else:
   state=json.loads((f/'state.json').read_text());require(state['actual_exit']==0 and state['startup_handshake'] and state['expected_firmware_hex']==state['observed_firmware_hex'],'BASIC completion failed')
   require(sha(f/'screen.bin')==r['screen_sha256'],'screen evidence changed')
  if r['profile']=='nitros9-l1':
   require(cal.get('ram_monitor_cycle_control')==77 and cal.get('ram_transient_free_pages',[0])[0:2]==[248,256] and cal.get('code_filter_peak_bytes')==2,'L1 observer controls missing')
   for filename,path in spec.get('rust_modules',{}).items():require(sha(f/filename)==r['rust_modules_sha256'][filename]==sha(ROOT/path),'profiled adapter changed')
   free=m['system_free_pages'];low,high,count,final=map(int,m['ram_observer_packet'].split())
   require((low,high,count,final)==(free['minimum'],free['maximum'],free['kernel_instruction_samples'],free['at_return']) and 0<=low<=final<=high<=256,'free page packet changed')
   budget=spec['os9_stack_bytes'];require(m['peak_stack_bytes']<budget,'main consumed entire declared stack')
  rows.append(dict(profile=r['profile'],id=r['id'],opt=r['opt'],peak_stack_bytes=m['peak_stack_bytes'],heap_measured=heap_measured,peak_rust_heap_block_bytes=after['peak'] if heap_measured else None,final_live_heap_bytes=after['live'] if heap_measured else None,allocations=after['allocations'] if heap_measured else None,allocation_failures=after['failures'] if heap_measured else None,observed_instructions=samples))
  if r['profile']=='nitros9-l1':rows[-1].update(minimum_system_free_bytes=low*256,return_system_free_bytes=final*256,reserved_stack_bytes=budget,stack_reservation_minus_observed_main=budget-m['peak_stack_bytes'])
 for profile in {r['profile'] for r in report['results']}:
  root=run/profile;manifest=json.loads((root/'build.json').read_text())
  for name,digest in manifest['source_sha256'].items():require(sha(ROOT/name)==digest,'runtime source changed')
  for name,digest in manifest['snapshot_sha256'].items():require(sha(root/'sysroot'/name)==digest,'profiled sysroot changed')
 a.output.parent.mkdir(parents=True,exist_ok=True)
 with a.output.with_suffix('.csv').open('w') as stream:
  writer=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for row in rows for k in row)),lineterminator='\n');writer.writeheader();writer.writerows(rows)
 evidence=[run/'summary.json',run/'calibration/observer.json']
 for r in report['results']:
  f=run/r['profile']/r['id']/('O'+r['opt']);platform='decb' if r['profile']=='decb' else 'os9'
  evidence += [f/'resources.json',f/Path(specs[platform][r['id']]['source']).name,f/('package/test.bin' if platform=='decb' else 'package/test.os9')]
 a.output.write_text(json.dumps(dict(status='PASS',heap_measured=requested.get('heap_measured',True),evidence_root=str(run),observer_sources_sha256=report['observer_sources_sha256'],evidence_sha256={str(path.relative_to(run)):sha(path) for path in evidence},calibration=cal,scope='ordinary main user instructions; excludes CRT, OS-9 kernel and IRQ frames; Rust arena block bytes exclude C/OS buffers; L1 free pages cover only main and all system allocations during that interval',results=rows,csv_sha256=sha(a.output.with_suffix('.csv'))),indent=2)+'\n')
 print('PASS:',len(rows),'verified stack/heap measurements' if requested.get('heap_measured',True) else 'verified stack/page measurements; heap not measured')
if __name__=='__main__':main()
