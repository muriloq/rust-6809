#!/usr/bin/env python3
"""Critical sections -> IRQ/FIRQ -> BASIC/kernel drivers, with runtime oracles."""
import argparse,hashlib,json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--jobs',type=int,default=4);a=p.parse_args();out=a.output.resolve()
 out.mkdir(parents=True,exist_ok=False);rows=[];env=dict(os.environ);py=sys.executable
 def persist(status):
  (out/'summary.json').write_text(json.dumps(dict(status=status,stages=rows),indent=2)+'\n')
 def stage(name,cmd,timeout=1200):
  started=time.monotonic();row=dict(name=name,command=list(map(str,cmd)),status='RUNNING');rows.append(row);persist('RUNNING')
  try:
   with (out/(name+'.log')).open('w')as log:r=subprocess.run(row['command'],cwd=ROOT,env=env,stdout=log,stderr=log,timeout=timeout)
   row.update(status='PASS'if r.returncode==0 else 'FAIL',returncode=r.returncode,seconds=time.monotonic()-started)
  except subprocess.TimeoutExpired:row.update(status='TIMEOUT',seconds=time.monotonic()-started)
  persist('RUNNING');print(name,row['status'],flush=True)
  if row['status']!='PASS':persist('FAIL');raise SystemExit(1)
 stage('compiler-fences',[py,'tools/test_compiler_fences.py','--output',out/'compiler-fences'])
 stage('critical-types',[py,'tools/test_critical_types.py','--output',out/'critical-types'])
 stage('input-emulator',[py,'tools/setup_input_devices.py','--jobs',a.jobs])
 env['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
 stage('rom',[py,'tools/smoke.py','--manifest','tests/firmware_cases.json','--target','rom','--reuse-rom','--results-dir',out/'rom'])
 stage('decb',[py,'tools/smoke.py','--manifest','tests/firmware_cases.json','--target','decb','--case','runtime_critical','--case','runtime_basic_firmware','--case','runtime_firmware_irq','--case','runtime_basic_inputs','--results-dir',out/'decb'])
 stage('os9',[py,'tools/smoke.py','--manifest','tests/os9_devices.json','--target','os9','--os9-profile','nitros9-l1','--os9-profile','nitros9-l2','--os9-profile','tandy-l2','--os9-profile','tandy-l2-beta','--os9-profile','tandy-windowing','--results-dir',out/'os9'])
 stage('legacy-irq',[py,'tools/smoke.py','--manifest','tests/runtime_cases.json','--case','runtime_irq','--target','rom','--reuse-rom','--results-dir',out/'legacy-irq'])
 stage('mutation-controls',[py,'tools/mutate_interrupts.py','--output',out/'mutations'])
 configs=[]
 for name in ['rom','decb','os9','legacy-irq']:
  for path in sorted((out/name).rglob('result.json')):
   result=json.loads(path.read_text());vectors=result.get('vectors')
   if not vectors:continue
   assert result['status']=='PASS' and all(v['status']=='PASS'and v['verified']for v in vectors),str(path)
   configs.append(dict(suite=name,id=result['id'],target=result['target'],opt=result['optimization'],vectors=len(vectors),result=str(path.relative_to(out))))
 evidence=dict(status='PASS',configurations=len(configs),verified_vectors=sum(c['vectors']for c in configs),checks=configs,compiler_llvm_sha256=hashlib.sha256((ROOT/'build/llvm/lib/libLLVM.so.24.0git').read_bytes()).hexdigest(),input_emulator=json.loads((ROOT/'build/xroar-input/manifest.json').read_text()))
 (out/'execution.json').write_text(json.dumps(evidence,indent=2)+'\n');persist('PASS');print('VERIFIED',evidence['configurations'],'configurations,',evidence['verified_vectors'],'vectors')
if __name__=='__main__':main()
