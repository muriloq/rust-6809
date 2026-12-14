#!/usr/bin/env python3
"""Compile an ordinary Rust main using the Disk BASIC std sysroot and existing disk pipeline."""
import argparse,hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
from smoke import ROOT,pack_disk,validate_decb
from std_paths import remap_paths
from memory_profile import resolve,footprint

def package_disk(binary,disk,layout="expanded"):
 if layout=="banked":
  from ebdt_disk import disk_image,read_files
  raw=Path(binary).read_bytes();validate_decb(raw,minimum=0x2700,maximum=0xfe00)
  size=int.from_bytes(raw[1:3],'big');start=int.from_bytes(raw[3:5],'big')
  if len(raw)!=size+10 or start!=0x2700:raise RuntimeError('banked staging requires one contiguous DECB load record')
  payload=raw[5:5+size];entry=int.from_bytes(raw[-2:],'big');padded=payload+bytes((-len(payload))%256)
  if start+len(padded)>0xfe00:raise RuntimeError('padded payload exceeds banked RAM')
  folder=Path(disk).parent
  subprocess.run([str(ROOT/'.sources/mc6809/bin/mc6809-decb-clang'),'-mcpu=mc6809','-nostdlib','-T'+str(ROOT/'runtime/decb-bank-stage.ld'),str(ROOT/'runtime/std_bank_stage.S'),'-o',str(folder/'bank.bin')],check=True,capture_output=True)
  gate=(folder/'bank.bin').read_bytes();validate_decb(gate,minimum=0x2500,maximum=0x2600)
  launcher=('10 PCLEAR 1\r20 CLEAR 200,&H23EF\r30 LOADM "BANK.BIN"\r40 OPEN "R",#1,"PROGRAM.DAT",256\r50 FIELD #1,255 AS A$,1 AS B$\r60 FOR I=1 TO '+str(len(padded)//256)+'\r70 GET #1,I\r80 V=VARPTR(A$):POKE &H26F0,PEEK(V+2):POKE &H26F1,PEEK(V+3)\r90 POKE &H26F2,&H27+I-1:POKE &H26F3,0\r100 EXEC &H2500\r110 NEXT I:CLOSE #1\r120 EXEC &H'+format(entry,'X')+'\r130 POKE &H3E10,66\r').encode()
  files=[('PROGRAM.DAT',1,0,padded),('BANK.BIN',2,0,gate),('TEST.BAS',0,255,launcher)]
  image=disk_image(files);decoded=read_files(image)
  for name,kind,flag,data in files:
   if (decoded[name]['type'],decoded[name]['ascii'],decoded[name]['data'])!=(kind,flag,data):raise RuntimeError('banked disk read-back mismatch')
  Path(disk).write_bytes(image);return
 if layout=="standard":pack_disk(binary,disk);return
 from ebdt_disk import disk_image,read_files
 raw=Path(binary).read_bytes();validate_decb(raw,minimum=0x2700,maximum=0x8000)
 launcher=b'10 PCLEAR 1\r20 CLEAR 200,&H25EF\r30 LOADM "TEST.BIN"\r40 EXEC\r50 POKE &H3E10,66\r'
 files=[('TEST.BIN',2,0,raw),('TEST.BAS',0,255,launcher)]
 image=disk_image(files);decoded=read_files(image)
 for name,kind,flag,data in files:
  if (decoded[name]['type'],decoded[name]['ascii'],decoded[name]['data'])!=(kind,flag,data):raise RuntimeError('disk read-back mismatch')
 Path(disk).write_bytes(image)

def compile_os9(args):
 out=args.output.resolve();out.mkdir(parents=True,exist_ok=True);source=args.source.resolve();shutil.copyfile(source,out/'input.rs')
 compiler=ROOT/'build/rust/host/stage1/bin/rustc'
 env=dict(os.environ,RUSTC_BOOTSTRAP='1',PATH=str(ROOT/'tools')+os.pathsep+os.environ['PATH'])
 cmd=[str(compiler),'-Zunstable-options',*(['-Zcrate-attr=feature(std_decb)'] if not args.freestanding else []),'--edition=2024','--crate-name=application','--target',str(ROOT/'targets/mc6809-unknown-os9.json'),'--sysroot',str(args.sysroot.resolve()),'-Cpanic=abort','-Copt-level='+args.opt,'-Clink-arg=-Wl,--gc-sections','-Clink-arg=-Wl,--defsym=__heap_size=0','-Clink-arg=-Wl,--defsym=__os9_mem_request='+str(args.os9_memory_request_bytes),'-Clink-arg=-Wl,--os9-name=regression','-Clink-arg=-Wl,-Map='+str(out/'program.map'),'--emit=link,obj,asm,llvm-ir',str(source),'-o',str(out/'test.os9')]
 cmd+=['--extern='+value for value in args.extern]
 cmd+=remap_paths(ROOT,application_sources=source.parent)
 cmd+=['-Lnative='+str(args.sysroot.resolve()/'lib/rustlib/mc6809-unknown-os9/lib')]
 cmd+=['-Clink-arg=-T'+str(args.sysroot.resolve()/'lib/rustlib/mc6809-unknown-os9/lib/os9-std.lds'),'-Clink-arg=-Wl,--defsym=__stack_size='+str(args.os9_stack_bytes)]
 if args.opt=='0' and args.compact_std:cmd+=['-Zmc6809-compact-std']
 if args.lto:cmd+=['-Clto=fat','-Cembed-bitcode=yes']
 cmd+=['-Clink-arg='+arg for arg in args.link_arg]
 with (out/'compile.log').open('w') as log:
  log.write(repr(cmd)+'\n');log.flush();run=subprocess.run(cmd,env=env,stdout=log,stderr=subprocess.STDOUT)
 status='BUILT' if run.returncode==0 else 'ASSEMBLE_OR_LINK_FAIL' if 'error: linking with' in (out/'compile.log').read_text() else 'COMPILE_FAIL'
 (out/'build-status.json').write_text(json.dumps(dict(status=status,execution='NOT_RUN',returncode=run.returncode))+'\n')
 (out/'build.json').write_text(json.dumps(dict(platform='os9',memory_profile=args.memory_profile,resolved_memory_profile=args.resolved_memory_profile,freestanding=args.freestanding,stack_bytes=args.os9_stack_bytes,memory_request_bytes=args.os9_memory_request_bytes,source=str(source),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),opt=args.opt,compact_std=args.opt=='0' and args.compact_std,lto=args.lto,command=cmd,execution='NOT_RUN'),indent=2)+'\n')
 if run.returncode:raise SystemExit(status+': see '+str(out/'compile.log'))
 with (out/'module-check.log').open('w') as log:
  checked=subprocess.run([sys.executable,str(ROOT/'.sources/llvm/tools/os9-module-check'),str(out/'test.os9')],stdout=log,stderr=subprocess.STDOUT)
 if checked.returncode:
  (out/'build-status.json').write_text(json.dumps(dict(status='ASSEMBLE_OR_LINK_FAIL',execution='NOT_RUN',detail='OS-9 module validation failed'))+'\n')
  raise SystemExit('ASSEMBLE_OR_LINK_FAIL: see '+str(out/'module-check.log'))
 try:
  usage=footprint((out/'test.os9').read_bytes(),args.resolved_memory_profile['footprint_limit_bytes'])
 except ValueError as error:
  (out/'build-status.json').write_text(json.dumps(dict(status='ASSEMBLE_OR_LINK_FAIL',execution='NOT_RUN',detail=str(error)))+'\n')
  raise SystemExit(str(error))
 metadata=json.loads((out/'build.json').read_text());metadata['footprint']=usage
 (out/'build.json').write_text(json.dumps(metadata,indent=2)+'\n')
 print(out/'test.os9')

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('source',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--sysroot',type=Path,default=ROOT/'build/std/sysroot');p.add_argument('--opt',choices=['0','2','z'],default='2');p.add_argument('--lto',action=argparse.BooleanOptionalAction,default=True);p.add_argument('--compact-std',action=argparse.BooleanOptionalAction,default=True,help='at O0, optimize dependencies for size and preserve application functions with optnone');p.add_argument('--extern',action='append',default=[],help='separately compiled Rust crate NAME=PATH');p.add_argument('--link-arg',action='append',default=[]);p.add_argument('--freestanding',action='store_true',help='use core from this sysroot with a user-provided C entry and panic handler');p.add_argument('--memory-profile',help='named explicit footprint budget from targets/memory-profiles.json');p.add_argument('--os9-stack-bytes',type=int);p.add_argument('--os9-memory-request-bytes',type=int);p.add_argument('--layout',choices=['auto','standard','expanded','banked'],default='auto');args=p.parse_args()
 info=args.sysroot.resolve().parent/'build.json'
 if not info.exists():p.error('std sysroot manifest missing; run tools/build_std.py')
 platform=json.loads(info.read_text()).get('platform','decb')
 try:args.resolved_memory_profile=resolve(args.memory_profile,platform,args.os9_stack_bytes,args.os9_memory_request_bytes)
 except ValueError as error:p.error(str(error))
 args.os9_stack_bytes=args.resolved_memory_profile['stack_bytes'];args.os9_memory_request_bytes=args.resolved_memory_profile['memory_request_bytes']
 if not 1024<=args.os9_stack_bytes<=6144 or args.os9_stack_bytes%256:p.error('OS-9 stack must be a 256-byte multiple in 1024..6144')
 if not 0<=args.os9_memory_request_bytes<=32768 or args.os9_memory_request_bytes%256:p.error('OS-9 memory request must be a 256-byte multiple in 0..32768')
 if platform!='os9' and (args.freestanding or args.os9_stack_bytes!=6144 or args.os9_memory_request_bytes!=8192):p.error('custom entry and OS-9 memory budgets require the OS-9 sysroot')
 if platform=='os9':return compile_os9(args)
 banked=bool(json.loads(info.read_text()).get('banked'))
 if args.layout=='auto':args.layout='banked' if banked else 'expanded'
 if (args.layout=='banked')!=banked:p.error('sysroot and memory layout differ; build --no-banked for ROM-mapped layouts')
 out=args.output.resolve();out.mkdir(parents=True,exist_ok=True);source=args.source.resolve();shutil.copyfile(source,out/'input.rs')
 env=dict(os.environ,RUSTC_BOOTSTRAP='1',PATH=str(ROOT/'tools')+os.pathsep+os.environ['PATH'])
 compiler=ROOT/'build/rust/host/stage1/bin/rustc'
 cmd=[str(compiler),'-Zunstable-options',*(['-Zcrate-attr=feature(std_decb)'] if not args.freestanding else []),'--edition=2024','--crate-name=application','--target',str(ROOT/'targets/mc6809-unknown-decb.json'),'--sysroot',str(args.sysroot.resolve()),'-Cpanic=abort','-Copt-level='+args.opt,'-Clink-arg=-Wl,--gc-sections','-Clink-arg=-Wl,-Map='+str(out/'program.map'),'--emit=link,obj,asm,llvm-ir',str(source),'-o',str(out/'test.bin')]
 cmd+=['--extern='+value for value in args.extern]
 cmd+=remap_paths(ROOT,application_sources=source.parent)
 cmd+=['-Lnative='+str(args.sysroot.resolve()/'lib/rustlib/mc6809-unknown-decb/lib')]
 if args.opt=='0' and args.compact_std:cmd+=['-Zmc6809-compact-std']
 if args.layout in ('expanded','banked'):cmd+=['-Clink-arg=-T'+str(ROOT/('runtime/decb-std-banked.ld' if args.layout=='banked' else 'runtime/decb-std.ld'))]
 cmd+=['-Clink-arg='+arg for arg in args.link_arg]
 if args.lto:cmd+=['-Clto=fat','-Cembed-bitcode=yes']
 with (out/'compile.log').open('w') as log:
  log.write(repr(cmd)+'\n');log.flush();run=subprocess.run(cmd,env=env,stdout=log,stderr=subprocess.STDOUT)
 if run.returncode:
  diagnostics=(out/'compile.log').read_text()
  status='ASSEMBLE_OR_LINK_FAIL' if 'error: linking with' in diagnostics else 'COMPILE_FAIL'
  (out/'build-status.json').write_text(json.dumps(dict(status=status,returncode=run.returncode,command=cmd),indent=2)+'\n')
  raise SystemExit(status+': see '+str(out/'compile.log'))
 try:package_disk(out/'test.bin',out/'test.dsk',args.layout)
 except Exception as error:
  (out/'build-status.json').write_text(json.dumps(dict(status='ASSEMBLE_OR_LINK_FAIL',detail=str(error)),indent=2)+'\n');raise
 (out/'build-status.json').write_text(json.dumps(dict(status='BUILT',execution='NOT_RUN'))+'\n')
 (out/'build.json').write_text(json.dumps(dict(source=str(source),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),opt=args.opt,dependency_opt='z' if args.opt=='0' and args.compact_std else args.opt,application_optnone=args.opt=='0' and args.compact_std,compact_std=args.opt=='0' and args.compact_std,layout=args.layout,lto=args.lto,command=cmd,execution='NOT_RUN'),indent=2)+'\n');print(out/'test.dsk')
if __name__=='__main__':main()
