#!/usr/bin/env python3
"""Check inherited standard I/O, reporting, OOM and abort on actual app products."""
import argparse,hashlib,json,re,shutil,subprocess
from pathlib import Path
from coco import CoCo,RunnerError,TrapError
from smoke import ROOT,StageFailure,symbols,command,pack_disk
from native_cc import driver
from test_product_entries import os9_product

def decb(folder,source,mode,expected):
 disk=folder/'test.dsk';shutil.copyfile(source/'test.dsk',disk)
 with CoCo(disk,folder/'xroar.log','decb',input_text=mode) as machine:
  r=machine.remote
  if r.command('Z2,3e10,1')!='OK':raise RunnerError('completion watchpoint failed')
  for _ in range(16):
   if r.read(0x3e10,1)==b'B':break
   if r.command('c')!='S05':raise TrapError('program did not return to BASIC')
  else:raise TimeoutError('BASIC completion missing')
  r.command('z2,3e10,1');raw=r.read(0x400,512);(folder/'screen.bin').write_bytes(raw)
  actual=int.from_bytes(r.read(symbols(source/'program.map')['coco_exit_status'],2),'big')
  if actual!=expected:raise StageFailure('WRONG_RESULT',f'exit status {actual}, expected {expected}')
  screen=bytes(b&63 for b in raw)
  texts=[f'OUT={ord(mode)}',f'ERR={ord(mode)}']
  if mode=='K':texts+=['VALUE=75']
  elif mode=='P':texts+=['panic: requested 123','src/lib.rs:']
  else:texts+=['allocation failed: 30000 bytes, alignment 1']
  for text in texts:
   # Firmware ASCII letters can be displayed with normal/inverse attributes;
   # preserve the six-bit glyph codes and accept the documented case mapping.
   candidates=[text,text.upper()]
   if not any(bytes(b&63 for b in t.encode()) in screen for t in candidates):
    raise StageFailure('WRONG_RESULT','screen diagnostic missing: '+text)
 return dict(completed=True,exit_status=actual,returned_to_basic=True)

def negative_console(folder,source):
 """Private runtime mutant claims successful writes but produces no output."""
 package=folder/'package';package.mkdir(parents=True)
 execution=folder/'execution';execution.mkdir()
 original=(ROOT/'runtime/services.c').read_text()
 before='int coco_console_write(int fd,const void *bytes,unsigned count){return write(fd,bytes,count);}'
 after='int coco_console_write(int fd,const void *bytes,unsigned count){(void)fd;(void)bytes;return count;}'
 if original.count(before)!=1:raise RuntimeError('console bridge moved; negative control needs review')
 mutant=package/'services-mutant.c';mutant.write_text(original.replace(before,after))
 command([driver('decb'),'-mcpu=mc6809','-O2','-ffunction-sections','-fdata-sections','-I'+str(ROOT/'runtime'),
          source/'entry.c',ROOT/'runtime/mulhi.c',mutant,source/'decb_fs.o',ROOT/'runtime/services_decb.S',
          source/'regression.o','-Wl,--gc-sections','-Wl,-Map='+str(package/'program.map'),'-o',package/'test.bin'],
          package/'link.log','ASSEMBLE_OR_LINK_FAIL')
 pack_disk(package/'test.bin',package/'test.dsk')
 try:decb(execution,package,'K',0)
 except StageFailure as error:
  if error.status!='WRONG_RESULT' or not error.detail.startswith('screen diagnostic missing:'):raise
  row=dict(status='PASS',observed_status=error.status,detail=error.detail,completed=True,exit_status=0,
           mutation='native console write returns count without output',
           production_source_sha256=hashlib.sha256(original.encode()).hexdigest(),
           mutant_source_sha256=hashlib.sha256(mutant.read_bytes()).hexdigest())
  (folder/'result.json').write_text(json.dumps(row,indent=2)+'\n');return row
 raise RuntimeError('missing-output mutant escaped the product oracle')

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--packages',type=Path,default=ROOT/'build/standard-products');p.add_argument('--output',type=Path,required=True);args=p.parse_args()
 out=args.output.resolve()
 if out.exists():p.error('use a fresh output directory')
 out.mkdir(parents=True);rows=[]
 for target,opts in [('decb',['2']),('os9',['0','2'])]:
  for opt in opts:
   for mode,expected in [('K',0),('P',101),('M',102)]:
    folder=out/target/('O'+opt)/mode;folder.mkdir(parents=True);source=args.packages.resolve()/(target+'-O'+opt)
    artifact=source/('test.dsk' if target=='decb' else 'test.os9')
    row=dict(target=target,opt=opt,input=mode,expected_exit=expected,artifact_sha256=hashlib.sha256(artifact.read_bytes()).hexdigest())
    try:
     if target=='decb':row.update(decb(folder,source,mode,expected))
     else:
      files={'stdout':f'OUT={ord(mode)}\r'.encode()+(b'VALUE=75\r' if mode=='K' else b'')}
      contains={}
      if mode=='K':files['stderr']=b'ERR=75\r'
      elif mode=='M':files['stderr']=b'ERR=77\rallocation failed: 30000 bytes, alignment 1\r'
      else:contains['stderr']=[b'ERR=80\rpanic: requested 123 at ',b'src/lib.rs:']
      row.update(os9_product(folder,source,expected=expected,files=files,redirect_stdout='/dd/stdout',redirect_stdin='/dd/stdin',stderr_file='/dd/stderr',initial_files={'stdin':mode.encode()},file_contains=contains))
      if mode=='P' and not re.search(rb'src/lib.rs:\d+:\d+\r$',(folder/'stderr').read_bytes()):raise StageFailure('WRONG_RESULT','panic location fields missing')
     row.update(status='PASS',verified=True)
    except Exception as error:
     row.update(status=getattr(error,'status','TIMEOUT' if isinstance(error,(TimeoutError,subprocess.TimeoutExpired)) else 'RUNNER_ERROR'),verified=False,detail=str(error))
    (folder/'result.json').write_text(json.dumps(row,indent=2)+'\n');rows.append(row);print(target,opt,mode,row['status'],row.get('detail',''),flush=True)
 negative=negative_console(out/'negative-control',args.packages.resolve()/'decb-O2') if all(r['verified'] for r in rows) else None
 summary=dict(status='PASS' if all(r['verified'] for r in rows) else 'FAIL',results=rows,negative_control=negative)
 (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');return 0 if summary['status']=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
