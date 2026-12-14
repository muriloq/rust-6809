#!/usr/bin/env python3
"""Build ordinary std binaries, run identical host/DECB source, and check both
explicit oracles and real BASIC completion. Each case gets a private .dsk.
"""
import argparse,concurrent.futures,hashlib,json,os,shutil,subprocess,sys,traceback
from pathlib import Path
from smoke import ROOT,StageFailure,symbols
from coco import CoCo,RunnerError,TrapError
MANIFEST=json.loads((ROOT/'tests/std/cases.json').read_text())
SPEC={c['id']:c for c in MANIFEST}
if len(SPEC)!=len(MANIFEST):raise RuntimeError('duplicate std test ID')
CASES=list(SPEC)

def execute(folder,package,test,expected=0,vector=None,storage=None,observer=None):
 from std_disk_gate import prepare,release
 (folder/'test.dsk').write_bytes(prepare((package/'test.dsk').read_bytes()))
 vector=SPEC[test]['vectors'][0] if vector is None else vector;input_text=bytes.fromhex(vector['stdin_hex']).decode()
 media=folder/'test.dsk';kind='decb';machine_options={}
 if storage:
  from hdbdos import ide_image
  media=folder/'test.img';media.write_bytes(ide_image({0:(folder/'test.dsk').read_bytes()},storage.get('volumes',4),storage.get('sector_offset',0)))
  kind='hdbdos';machine_options=dict(firmware_rom=storage['rom'],ide_base=storage.get('ide_base',0xff50))
 with CoCo(media,folder/'xroar.log',kind,input_text=input_text,attach_delay=vector.get('attach_delay',0),**machine_options) as machine:
  r=machine.remote;labels=symbols(package/'program.map')
  firmware=Path(os.environ.get('COCO_ROMS','/home/muriloq/ebdt/web-emulators/coco'))/'extbas11.rom'
  firmware_signature=firmware.read_bytes()[:64]
  # In the expanded profile $3e10 contains application code during LOADM.
  # Install the return watchpoint only after the actual CRT entry is reached.
  r.sock.settimeout(120)
  release(r)
  r.until(labels['_start']);entry_regs=r.registers()
  layout=json.loads((package/'build.json').read_text()).get('layout')
  if layout=='banked':
   image=(package/'test.bin').read_bytes();length=int.from_bytes(image[1:3],'big');start=int.from_bytes(image[3:5],'big')
   high=max(start,0x8000);end=start+length
   if end>high and r.read(high,end-high)!=image[5+high-start:5+length]:raise StageFailure('WRONG_RESULT','RAM-mode staged payload differs above ROM boundary')
  r.write(0x2600,b'\xa5'*16);r.write(0x1800,b'\xa5'*16)
  resources=observer(r) if observer else None
  restored_regs=None
  if layout=='banked':
   r.until(labels['std_banked_resume']);regs=r.registers();restored_regs=regs
   if regs['s']!=entry_regs['s']+2 or regs['dp']!=entry_regs['dp']:raise StageFailure('WRONG_RESULT','CRT stack/direct-page restoration differs')
   if regs['cc']&0x50!=0x50:raise StageFailure('WRONG_RESULT','RAM execution returned with interrupts enabled')
  if r.command('Z2,3e10,1')!='OK':raise RunnerError('completion watchpoint unavailable')
  for _ in range(16):
   if r.command('c')!='S05':raise TrapError('program stopped before BASIC return')
   if r.read(0x3e10,1)==b'B':break
  else:raise TimeoutError('BASIC completion missing')
  r.command('z2,3e10,1');screen=r.read(0x400,512);(folder/'screen.bin').write_bytes(screen)
  actual=int.from_bytes(r.read(labels['coco_exit_status'],2),'big')
  observed_firmware=r.read(0x8000,64)
  (folder/'state.json').write_text(json.dumps(dict(expected_exit=expected,actual_exit=actual,entry=entry_regs,restored=restored_regs,completion_registers=r.registers(),startup_handshake=True,expected_firmware_hex=firmware_signature.hex(),observed_firmware_hex=observed_firmware.hex()),indent=2)+'\n')
  if actual!=expected:raise StageFailure('WRONG_RESULT',f'exit {actual}, expected {expected}')
  if r.read(0x1800,16)!=b'\xa5'*16:raise StageFailure('WRONG_RESULT','stack exceeded reserved budget')
  if observed_firmware!=firmware_signature:raise StageFailure('WRONG_RESULT','BASIC ROM mapping not restored')
  if r.read(0x2600,16)!=b'\xa5'*16:raise StageFailure('WRONG_RESULT','BASIC/application boundary guard modified')
  glyphs=bytes(b&63 for b in screen)
  for text in vector['target_output_contains']:
   if not any(bytes(b&63 for b in t.encode()) in glyphs for t in (text,text.upper())):raise StageFailure('WRONG_RESULT','missing output '+text)

 if storage:
  from hdbdos import extract_volume
  (folder/'test.dsk').write_bytes(extract_volume(media.read_bytes(),0,storage.get('sector_offset',0)))
 from ebdt_disk import read_files
 expected_files={'fs_update':{'STD.BIN':bytes([1,76])},'fs_paths':{'NEW.BIN':bytes([75,2])},'fs_copy':{'SRC.BIN':bytes([75,2]),'DST.BIN':bytes([75,2])},'fs_modes':{'MODES.BIN':b''},'fd_ownership':{'RAW.BIN':bytes([75,2])},'io_errno':{'EXIST.X':bytes([75])}}.get(test,{})
 expected_files={**expected_files,**{k:bytes.fromhex(v) for k,v in vector.get('expected_files',{}).items()}}
 if expected_files:
  files=read_files((folder/'test.dsk').read_bytes())
  for name,data in expected_files.items():
   actual_file=files.get(name,{}).get('data');(folder/(name+'.actual')).write_bytes(actual_file or b'')
   if actual_file!=data:raise StageFailure('WRONG_RESULT','independent disk read-back failed: '+name)
 verified_volumes={}
 if vector.get('expected_volume_files'):
  if not storage:raise StageFailure('UNSUPPORTED','volume-image oracle requires HDB-DOS storage')
  for volume,volume_files in vector['expected_volume_files'].items():
   disk=extract_volume(media.read_bytes(),int(volume),storage.get('sector_offset',0));(folder/('volume-'+volume+'.dsk')).write_bytes(disk)
   files=read_files(disk)
   for name,data in volume_files.items():
    if files.get(name,{}).get('data')!=bytes.fromhex(data):raise StageFailure('WRONG_RESULT','IDE volume '+volume+' file '+name+' differs')
   verified_volumes[volume]=volume_files
 return dict(resources=resources,completed=True,exit_status=actual,returned_to_basic=True,screen_sha256=hashlib.sha256(screen).hexdigest(),files_verified={k:v.hex() for k,v in expected_files.items()},volume_files_verified=verified_volumes,storage_image_sha256=hashlib.sha256(media.read_bytes()).hexdigest() if storage else None)

def case(out,sysroot,test,opt,run,storage=None):
 folder=out/test/('O'+opt);folder.mkdir(parents=True);source=out/'sources'/Path(SPEC[test]['source']).name;expected=SPEC[test]['vectors'][0]['expected_exit']
 row=dict(id=test,opt=opt,input_hex=SPEC[test]['vectors'][0]['stdin_hex'],expected_exit=expected,requires=SPEC[test]['requires'],expected_output=SPEC[test]['vectors'][0]['target_output_contains'],source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),support_sha256=hashlib.sha256((out/'sources/support.rs').read_bytes()).hexdigest())
 shutil.copyfile(source,folder/'source.rs');shutil.copyfile(out/'sources/support.rs',folder/'support.rs')
 try:
  if 'heap-512' in SPEC[test]['requires'] and json.loads((out/'build.json').read_text())['heap_bytes']!=512:raise StageFailure('UNSUPPORTED','this allocator stress case requires the declared 512-byte heap')
  if 'hdbdos' in SPEC[test]['requires'] and not storage:raise StageFailure('UNSUPPORTED','this case requires the declared HDB-DOS controller profile')
  env=dict(os.environ,RUSTC_BOOTSTRAP='1',RUST_BACKTRACE='0',RUST_LIB_BACKTRACE='0')
  with (folder/'host-compile.log').open('w') as log:subprocess.run([str(ROOT/'.tools/bootstrap/bin/rustc'),'--edition=2024','-Cpanic=abort','-Copt-level='+opt,str(source),'-o',str(folder/'host')],check=True,stdout=log,stderr=subprocess.STDOUT,env=env)
  host=subprocess.run([str(folder/'host')],input=bytes.fromhex(row['input_hex']).replace(b'\r',b'\n'),capture_output=True,cwd=folder,timeout=30)
  (folder/'host-output').write_bytes(host.stdout+host.stderr)
  output=host.stdout+host.stderr
  if (host.returncode!=0 if expected==0 else host.returncode>=0) or any(t.encode() not in output for t in SPEC[test]['vectors'][0]['host_output_contains']):raise StageFailure('WRONG_RESULT','host oracle failed')
  row['host']='PASS'
  with (folder/'driver.log').open('w') as log:
   probes=SPEC[test].get('native_probes',[])
   row['native_probes_sha256']={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in probes}
   run_compile=subprocess.run([sys.executable,str(ROOT/'tools/rustc_std.py'),str(source),'--output',str(folder/'package'),'--sysroot',str(sysroot),'--opt',opt,*['--link-arg='+str(ROOT/p) for p in probes]],stdout=log,stderr=subprocess.STDOUT)
  if run_compile.returncode:
   info=folder/'package/build-status.json';stage=json.loads(info.read_text()).get('status','COMPILE_FAIL') if info.exists() else 'COMPILE_FAIL'
   raise StageFailure(stage,'see package/compile.log and driver.log')
  selected=symbols(folder/'package/program.map')
  if any(name not in selected for name in SPEC[test].get('required_symbols',[])):raise StageFailure('ASSEMBLE_OR_LINK_FAIL','required native helper not selected')
  row['artifact_sha256']=hashlib.sha256((folder/'package/test.dsk').read_bytes()).hexdigest()
  if run:row.update(execute(folder,folder/'package',test,expected,storage=storage),status='PASS',verified=True,storage='hdbdos' if storage else 'decb')
  else:row.update(status='NOT_RUN',verified=False)
 except Exception as e:
  row.update(status=getattr(e,'status','TIMEOUT' if isinstance(e,(TimeoutError,subprocess.TimeoutExpired)) else 'PANIC_OR_TRAP' if isinstance(e,TrapError) else 'RUNNER_ERROR'),detail=getattr(e,'detail',str(e)),verified=False)
  (folder/'exception.log').write_text(traceback.format_exc())
 (folder/'result.json').write_text(json.dumps(row,indent=2)+'\n');print(test,'O'+opt,row['status'],row.get('detail',''),flush=True);return row

def negative_console(out,sysroot,storage=None):
 from native_cc import driver,compile_c
 folder=out/'negative-console';folder.mkdir()
 source=folder/'mutant.c';source.write_text('int __wrap_coco_console_write(int fd,const void *p,unsigned n){(void)fd;(void)p;return n;}\n')
 obj=folder/'mutant.o';compile_c(driver('decb'),source,obj,'2',folder/'native.log')
 package=folder/'package'
 with (folder/'driver.log').open('w') as log:
  subprocess.run([sys.executable,str(ROOT/'tools/rustc_std.py'),str(ROOT/'tests/std/main_vec.rs'),'--sysroot',str(sysroot),'--output',str(package),'--link-arg='+str(obj),'--link-arg=-Wl,--wrap=coco_console_write'],stdout=log,stderr=subprocess.STDOUT,check=True)
 try:execute(folder,package,'main_vec',vector=next(c for c in MANIFEST if c['id']=='main_vec')['vectors'][0],storage=storage)
 except StageFailure as e:
  if e.status!='WRONG_RESULT' or not e.detail.startswith('missing output'):raise
  state=json.loads((folder/'state.json').read_text());assert state['actual_exit']==0
  row=dict(status='PASS',observed_status=e.status,detail=e.detail,verified_completion=True,actual_exit=0,mutation='console write returns successful count without displaying bytes')
  (folder/'result.json').write_text(json.dumps(row,indent=2)+'\n');return row
 raise RuntimeError('missing-output mutant escaped the oracle')

def main():
 global SPEC
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--sysroot',type=Path,default=ROOT/'build/std/sysroot');p.add_argument('--manifest',type=Path,default=ROOT/'tests/std/cases.json');p.add_argument('--cases',nargs='+');p.add_argument('--opt',nargs='+',choices=['0','2','z'],default=['0','2']);p.add_argument('--jobs',type=int,default=2);p.add_argument('--compile-only',action='store_true');p.add_argument('--storage',choices=['decb','hdbdos'],default='decb');p.add_argument('--hdbdos-rom',type=Path);p.add_argument('--ide-base',type=lambda v:int(v,0),choices=[0xff50,0xff70],default=0xff50);p.add_argument('--sector-offset',type=lambda v:int(v,0),default=0);p.add_argument('--volumes',type=int,default=4);args=p.parse_args()
 manifest=json.loads(args.manifest.read_text())
 if args.storage=='hdbdos' and args.manifest.resolve()==(ROOT/'tests/std/cases.json').resolve():manifest+=json.loads((ROOT/'tests/std/hdbdos.json').read_text())
 SPEC={c['id']:c for c in manifest}
 if len(SPEC)!=len(manifest):p.error('duplicate std case ID')
 args.cases=args.cases or list(SPEC)
 if set(args.cases)-SPEC.keys():p.error('unknown std case ID')
 if any(len(SPEC[t]['vectors'])!=1 for t in args.cases):p.error('each std executable currently requires one transport vector; split input variants into independent cases')
 out=args.output.resolve()
 if out.exists():p.error('use a fresh output directory')
 out.mkdir(parents=True)
 storage=None
 if args.storage=='hdbdos':
  if not 4<=args.volumes<=256:p.error('the HDB-DOS regression profile requires 4..256 volumes')
  from hdbdos import firmware
  rom=args.hdbdos_rom.resolve() if args.hdbdos_rom else firmware(out/'firmware',args.ide_base,args.sector_offset)
  storage=dict(rom=rom,ide_base=args.ide_base,sector_offset=args.sector_offset,volumes=args.volumes)
 source_snapshot=out/'sources';source_snapshot.mkdir()
 for test in args.cases:shutil.copyfile(ROOT/SPEC[test]['source'],source_snapshot/Path(SPEC[test]['source']).name)
 shutil.copyfile(ROOT/'tests/std/support.rs',source_snapshot/'support.rs')
 (out/'cases.json').write_text(json.dumps([SPEC[t] for t in args.cases],indent=2)+'\n')
 original=args.sysroot.resolve();snapshot=out/'sysroot'
 shutil.copytree(original,snapshot,ignore=shutil.ignore_patterns('rmeta*'))
 info=json.loads((original.parent/'build.json').read_text());info['snapshot_of']=str(original)
 origins=[args.manifest.resolve()]
 if args.storage=='hdbdos' and args.manifest.resolve()==(ROOT/'tests/std/cases.json').resolve():origins.append(ROOT/'tests/std/hdbdos.json')
 info['case_manifest_sources']={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in origins}
 info['execution_sources_sha256']={str((ROOT/'tools'/n).relative_to(ROOT)):hashlib.sha256((ROOT/'tools'/n).read_bytes()).hexdigest() for n in ['test_std.py','coco.py','ebdt_disk.py','hdbdos.py','std_disk_gate.py']}
 info['storage']=dict(kind=args.storage,**({k:str(v) if isinstance(v,Path) else v for k,v in storage.items()} if storage else {}))
 if storage:info['storage']['rom_sha256']=hashlib.sha256(storage['rom'].read_bytes()).hexdigest()
 info['snapshot_sha256']={str(f.relative_to(snapshot)):hashlib.sha256(f.read_bytes()).hexdigest() for f in snapshot.rglob('*') if f.is_file()}
 (out/'build.json').write_text(json.dumps(info,indent=2)+'\n');args.sysroot=snapshot
 with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:rows=list(pool.map(lambda pair:case(out,args.sysroot.resolve(),*pair,not args.compile_only,storage=storage),[(t,o) for t in args.cases for o in args.opt]))
 summary=dict(status='PASS' if all(r['status']=='PASS' for r in rows) else 'NOT_RUN' if args.compile_only and all(r['status']=='NOT_RUN' for r in rows) else 'FAIL',results=rows)
 if summary['status']=='PASS':summary['negative_control']=negative_console(out,args.sysroot,storage=storage)
 (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');return 0 if summary['status'] in ('PASS','NOT_RUN') else 1
if __name__=='__main__':raise SystemExit(main())
