#!/usr/bin/env python3
"""Measure actual instruction-boundary S and Rust arena peaks, then verify output.

Requires tools/setup_stack_profiler.py. The ordinary Rust test body is unchanged.
The measured interval is ordinary main's call/return; CRT and metric collection
are outside it. OS-9 kernel/other processes are excluded using task/MMU state and the
common kernel page. Interrupt frames in that page are outside this measurement.
"""
import argparse,hashlib,json,os,shutil,sys
from pathlib import Path
from bench_measure import monitor,calibrate
from coco import CoCo,MAILBOX,RunnerError
from smoke import symbols,build_rom
from native_cc import driver,compile_c
from test_std_os9 import command,validate
ROOT=Path(__file__).resolve().parents[1]
BINARY=ROOT/'.tools/xroar-stack/bin/xroar'
DEFAULT_CASES=['main_vec','resource_witness','float_parse_boundaries64','combo_seed_1_k75']

def unpack(data):
 if len(data)!=20:raise RunnerError('heap packet must contain ten u16 words')
 values=[int.from_bytes(data[n:n+2],'big') for n in range(0,20,2)]
 names=['capacity','live','peak','allocations','failures']
 return [dict(zip(names,values[n:n+5])) for n in (0,5)]

def observer(remote):
 if monitor(remote,'stack version')!='coco-stack-v1':raise RunnerError('stack observer version mismatch')
 if remote.command('Z2,ff7d,1')!='OK':raise RunnerError('resource marker watchpoint unavailable')
 def marker(value):
  if remote.command('c')!='S05' or remote.registers()['a']!=value:
   raise RunnerError('resource marker missing or out of order')
  return remote.registers()
 begin=marker(0x5a);address=begin['x'];top=begin['s']+2
 initial=unpack(remote.read(address,20))[0]
 filt=(-1,-1,-1)
 if 'init' in remote.regs:
  if begin['u']!=0 or not begin['init']&1:raise RunnerError('OS-9 profiler requires L2 user task with U=0')
  bank=begin['page'].to_bytes(16,'big')[8]&63
  filt=(remote.regs['init'][0],remote.regs['page'][0],bank)
 monitor(remote,f'stack start 0 {top:x} '+ ' '.join(map(str,filt)))
 end=marker(0x5b)
 raw=monitor(remote,'stack stop').split()
 if len(raw)!=4:raise RunnerError('malformed stack observer packet')
 minimum,maximum,samples,bad=map(int,raw)
 if bad or not samples or not 0<=minimum<=maximum<=top:raise RunnerError('invalid stack interval/bounds')
 ready=marker(0x5c)
 if ready['x']!=address or end['s']!=begin['s']:raise RunnerError('main changed marker pointer or stack balance')
 packet=remote.read(address,20)
 initial2,final=unpack(packet)
 if initial2!=initial or not final['live']<=final['peak']<=final['capacity']:raise RunnerError('invalid heap counters')
 remote.command('z2,ff7d,1')
 return dict(scope='ordinary main call/return, excludes CRT and observer; OS-9 user instructions below $e000 only; kernel/IRQ frames excluded',
   caller_sp=top,minimum_sp=minimum,maximum_sp=maximum,peak_stack_bytes=top-minimum,
   observed_instructions=samples,mmu_filter=filt,heap_before=initial,heap_after=final,
   heap_packet_hex=packet.hex(),observer_packet=' '.join(raw),entry_registers=begin,return_registers=end,
   heap_scope='Rust global arena block bytes; excludes C allocator, OS and file buffers')

def calibration(out):
 folder=out/'calibration';folder.mkdir()
 (folder/'empty.c').write_text('')
 command([driver('rom'),'-c','-mcpu=mc6809',folder/'empty.c','-o',folder/'regression.o'],folder/'build.log')
 build_rom(folder,'2',str(driver('rom')),ROOT/'build/sysroot/lib/rustlib/mc6809-unknown-none/lib',[],ROOT/'benchmarks/calibration.S')
 labels=symbols(folder/'program.map');clock=calibrate(folder,labels)
 with CoCo(folder/'test.rom',folder/'observer.log','rom',pseudo_regs=True) as machine:
  r=machine.remote;r.until(labels['calibration_ready']);r.write(MAILBOX+2,b'\0\1');r.until(labels['stack_depth'])
  regs=r.registers();top=regs['s']+2;ret=int.from_bytes(r.read(regs['s'],2),'big')
  if monitor(r,'stack version')!='coco-stack-v1':raise RunnerError('wrong observer binary')
  monitor(r,f'stack start 3510 {top:x} -1 -1 -1');r.until(ret)
  values=list(map(int,monitor(r,'stack stop').split()))
  if len(values)!=4 or values[3] or top-values[0]!=135 or not values[2]:raise RunnerError('135-byte unwritten-frame control failed')
 result=dict(status='PASS',clock_controls=clock,observer_minimum_sp=values[0],observer_peak_bytes=135,
             observer_instructions=values[2],binary_sha256=hashlib.sha256(BINARY.read_bytes()).hexdigest())
 (folder/'observer.json').write_text(json.dumps(result,indent=2)+'\n');return result

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True)
 p.add_argument('--cases',nargs='+',default=DEFAULT_CASES)
 p.add_argument('--profile',nargs='+',default=['decb','nitros9-l2','tandy-l2'],choices=['decb','nitros9-l2','tandy-l2','tandy-l2-beta','tandy-windowing'])
 p.add_argument('--opt',nargs='+',default=['0','2'],choices=['0','2']);p.add_argument('--calibrate-only',action='store_true');a=p.parse_args()
 out=a.output.resolve()
 if out.exists():p.error('fresh output directory required')
 for profile in a.profile:
  known={s['id'] for s in json.loads((ROOT/('tests/std/cases.json' if profile=='decb' else 'tests/std/os9.json')).read_text())}
  if set(a.cases)-known:p.error('unknown cases for '+profile+': '+str(sorted(set(a.cases)-known)))
 out.mkdir(parents=True);os.environ['XROAR']=str(BINARY)
 result=dict(calibration=calibration(out),results=[],requested=dict(cases=[] if a.calibrate_only else a.cases,profiles=a.profile,opts=a.opt),
  observer_sources_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),ROOT/'tools/setup_stack_profiler.py',ROOT/'patches/xroar-stack-profiler.patch',ROOT/'tests/adapters/std_resource.S',ROOT/'tests/adapters/std_resource_main.c',ROOT/'tests/adapters/std_os9_main.c',ROOT/'tests/std/support.rs',ROOT/'tests/std/cases.json',ROOT/'tests/std/os9.json']})
 if not a.calibrate_only:
  for profile in a.profile:
   platform='decb' if profile=='decb' else 'os9';original=ROOT/('build/std/sysroot' if platform=='decb' else 'build/std-os9/sysroot')
   root=out/profile;root.mkdir();sysroot=root/'sysroot';shutil.copytree(original,sysroot)
   specs={s['id']:s for s in json.loads((ROOT/('tests/std/cases.json' if platform=='decb' else 'tests/std/os9.json')).read_text())}
   manifest=json.loads((original.parent/'build.json').read_text());manifest['snapshot_sha256']={str(f.relative_to(sysroot)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sysroot.rglob('*') if f.is_file()}
   (root/'build.json').write_text(json.dumps(manifest,indent=2)+'\n')
   for name in a.cases:
    spec=specs[name];v=dict(spec['vectors'][0])
    if v['expected_exit']:raise ValueError('main-return profiler cannot measure aborting programs')
    for opt in a.opt:
     f=root/name/('O'+opt);f.mkdir(parents=True);row=dict(id=name,profile=profile,opt=opt,verified=False)
     try:
      source=f/Path(spec['source']).name;shutil.copyfile(ROOT/spec['source'],source);shutil.copyfile(ROOT/'tests/std/support.rs',f/'support.rs')
      wrapper=(ROOT/'tests/adapters/std_resource_main.c').read_text()
      if platform=='os9':
       base=(ROOT/'tests/adapters/std_os9_main.c').read_text()
       prefix=wrapper[wrapper.index('extern void __coco_std_heap_reset'):wrapper.index('int __wrap_main')]
       base=base.replace('int __wrap_main',prefix+'int __wrap_main')
       wrapper=base.replace('status=__real_main(argc,argv);','__coco_std_heap_reset();__coco_std_heap_stats(words);coco_profile_begin(words);\n status=__real_main(argc,argv);\n coco_profile_end(words);__coco_std_heap_stats(words+5);coco_profile_ready(words);')
      (f/'entry.c').write_text(wrapper);flags=['-DOS9_COCO3=1'] if platform=='os9' else []
      compile_c(driver(platform),f/'entry.c',f/'entry.o','2',f/'native.log',os9=platform=='os9',extra_flags=flags)
      link=[f/'entry.o',ROOT/'tests/adapters/std_resource.S','-Wl,--wrap=main',*flags]
      if platform=='os9':link.append(ROOT/'tests/adapters/os9_locations.S')
      link += [ROOT/probe for probe in spec.get('native_probes',[])]
      command([sys.executable,ROOT/'tools/rustc_std.py',source,'--output',f/'package','--sysroot',sysroot,'--opt',opt,*['--link-arg='+str(arg) for arg in link]],f/'build.log')
      row['artifact_sha256']=hashlib.sha256((f/('package/test.bin' if platform=='decb' else 'package/test.os9')).read_bytes()).hexdigest()
      row['source_sha256']=hashlib.sha256(source.read_bytes()).hexdigest()
      if platform=='decb':
       from test_std import execute
       row.update(execute(f,f/'package',name,vector=v,observer=observer));row.update(status='PASS',verified=True)
      else:
       from os9 import execute_os9
       shutil.copyfile(f/'package/test.os9',f/'test.os9');common=['-mcpu=mc6809','-O2','-Wl,--gc-sections','-Wl,--defsym=__heap_size=128','-Wl,--defsym=__os9_mem_request=4096']
       command([driver('os9'),*common,ROOT/'runtime/os9_supervisor.c',ROOT/'runtime/os9_supervisor.S','-o',f/'runner.os9'],f/'build.log')
       command([driver('os9'),*common,'-DOS9_EMULATOR_COMPLETE=1',ROOT/'runtime/os9_completion.c','-o',f/'finish.os9'],f/'build.log')
       v.update(collect_files=['errors',*v.get('expected_files',{})],startup_prefix='chd /dd\r',reserve_std_space=True)
       modules=[ROOT/'.sources/mc6809/lib/clang/24/lib/mc6809-unknown-os9/FPO9'] if v.get('fpo9',True) else []
       row.update(execute_os9(f,[v],profile=profile,validator=validate,additional_modules=modules,observer=observer)[0])
      if row.get('verified') and name=='resource_witness':
       m=row['resources']
       if m['peak_stack_bytes']<1028 or m['heap_after']['peak']<48 or m['heap_after']['live']!=0:
        raise RunnerError('resource witness did not expose its live arrays and allocations')
     except Exception as e:
      import traceback
      row.update(status='RUNNER_ERROR',verified=False,detail=traceback.format_exc())
     (f/'resources.json').write_text(json.dumps(row,indent=2)+'\n');result['results'].append(row);print(profile,name,'O'+opt,row['status'],flush=True)
 result['status']='PASS' if all(r.get('verified') for r in result['results']) else 'FAIL'
 (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n');return 0 if result['status']=='PASS' else 1

if __name__=='__main__':raise SystemExit(main())
