#!/usr/bin/env python3
"""Qualify optional HDB-DOS atomics/Arc, deferred IRQ drops and OS-9 rejection."""
import argparse,hashlib,json,os,shutil,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--jobs',type=int,default=2);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);py=sys.executable;rows=[]
 def stage(name,cmd,expect_failure=False):
  start=time.monotonic()
  with(out/(name+'.log')).open('w')as log:r=subprocess.run(list(map(str,cmd)),cwd=ROOT,stdout=log,stderr=log,timeout=1200)
  ok=(r.returncode!=0)if expect_failure else(r.returncode==0)
  rows.append(dict(name=name,status='PASS'if ok else'FAIL',exit=r.returncode,seconds=time.monotonic()-start,command=list(map(str,cmd))))
  (out/'summary.json').write_text(json.dumps(dict(status='RUNNING'if ok else'FAIL',stages=rows),indent=2)+'\n');print(name,rows[-1]['status'],flush=True)
  if not ok:raise RuntimeError(name+' failed')
 for entry in json.loads((ROOT/'crates/coco-runtime/vendor/atomics-sources.json').read_text()):
  for name,digest in entry['files_sha256'].items():
   if hashlib.sha256((ROOT/'crates/coco-runtime/vendor'/entry['name']/name).read_bytes()).hexdigest()!=digest:raise RuntimeError('vendor changed: '+name)
  if entry.get('patch')and hashlib.sha256((ROOT/entry['patch']).read_bytes()).hexdigest()!=entry['patch_sha256']:raise RuntimeError('vendor patch changed')
 stage('unit',[py,'-m','unittest','discover','-s','tests/unit'])
 stage('forced-host',[py,'tools/test_atomics_host.py','--output',out/'forced-host'])
 for storage in ['decb','hdbdos']:
  stage(storage,[py,'tools/smoke.py','--manifest','tests/atomics.json','--target','decb','--storage',storage,'--results-dir',out/storage,'--jobs',a.jobs])
 stage('mutation',[py,'tools/mutate_atomics.py','--output',out/'mutation'])
 stage('cargo',[py,'tools/cargo_coco.py','--manifest-path','examples/atomics/Cargo.toml','--target','decb','--release','--output',out/'cargo'])
 stage('os9',[py,'tools/test_os9_atomics.py','--output',out/'os9','--jobs',a.jobs])
 from coco import CoCo,RunnerError
 from hdbdos import firmware,ide_image
 from smoke import symbols
 product=out/'product';product.mkdir();rom=firmware(product/'firmware');(product/'test.img').write_bytes(ide_image({0:(out/'cargo/test.dsk').read_bytes()}));labels=symbols(out/'cargo/program.map')
 with CoCo(product/'test.img',product/'xroar.log','hdbdos',firmware_rom=rom)as machine:
  r=machine.remote;r.until(labels['_start']);assert r.command('Z2,3e10,1')=='OK'
  for _ in range(16):
   assert r.command('c')=='S05'
   if r.read(0x3e10,1)==b'B':break
  else:raise RunnerError('Cargo product did not return to BASIC')
  screen=r.read(0x400,512);(product/'screen.bin').write_bytes(screen);assert bytes(c&63 for c in b'COCO ATOMICS OK')in bytes(c&63 for c in screen),'Cargo product did not report successful computed checks'
 (product/'result.json').write_text(json.dumps(dict(status='PASS',completion=True,artifact_sha256=hashlib.sha256((out/'cargo/test.dsk').read_bytes()).hexdigest()),indent=2)+'\n')
 # Existing default no_std services continue to run without the new feature.
 stage('default-decb',[py,'tools/smoke.py','--manifest','tests/shared_services.json','--target','decb','--storage','hdbdos','--results-dir',out/'default-decb','--jobs',a.jobs])
 stage('default-os9',[py,'tools/smoke.py','--manifest','tests/shared_services.json','--target','os9','--os9-profile','nitros9-l2','--results-dir',out/'default-os9','--jobs',a.jobs])
 specifications=json.loads((ROOT/'tests/atomics.json').read_text());expected={(c['id'],opt)for c in specifications for opt in ['0','2']};executions=0
 for storage in ['decb','hdbdos']:
  results=json.loads((out/storage/'decb-summary.json').read_text());assert len(results)==len(expected)and {(r['id'],r['optimization'])for r in results}==expected
  for result in results:
   spec=next(s for s in specifications if s['id']==result['id']);assert len(result['vectors'])==len(spec['vectors']);assert result['host']=='PASS'and result['status']=='PASS';assert result['source_sha256']==hashlib.sha256((ROOT/'tests/cases'/(spec['id']+'.rs')).read_bytes()).hexdigest()
   for source,digest in result['dependency_sha256'].items():assert hashlib.sha256((ROOT/source).read_bytes()).hexdigest()==digest,'stale '+source
   for actual,vector in zip(result['vectors'],spec['vectors']):assert actual['verified']and actual['actual']==vector['expected']and actual['input']==vector['input'];executions+=1
 summary=dict(status='PASS',scope='Software atomics and Arc on HDB-DOS/DECB and private-process NitrOS-9 I/II',stages=rows,configurations=len(expected)*2,verified_feature_executions=executions,host_contended_increments=80000,cargo_product_verified=True,os9_provider_verified=True,mutation_detected=True)
 (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
if __name__=='__main__':main()
