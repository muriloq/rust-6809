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
 stage('decb',[py,'tools/smoke.py','--manifest','tests/firmware_cases.json','--target','decb','--case','runtime_critical','--case','runtime_basic_firmware','--case','runtime_basic_float','--case','runtime_basic_float_bounds','--case','runtime_basic_float_precision','--case','runtime_basic_float_input_encoding','--case','runtime_basic_float_math','--case','runtime_firmware_irq','--case','runtime_basic_inputs','--results-dir',out/'decb'])
 stage('os9',[py,'tools/smoke.py','--manifest','tests/os9_devices.json','--target','os9','--os9-profile','nitros9-l1','--os9-profile','nitros9-l2','--os9-profile','tandy-l2','--os9-profile','tandy-l2-beta','--os9-profile','tandy-windowing','--results-dir',out/'os9'])
 stage('combined-rom',[py,'tools/smoke.py','--manifest','tests/interrupt_stress.json','--target','rom','--reuse-rom','--results-dir',out/'combined-rom'])
 stage('combined-decb',[py,'tools/smoke.py','--manifest','tests/interrupt_stress.json','--case','runtime_irq_driver_interleave','--target','decb','--results-dir',out/'combined-decb'])
 stage('os9-keyboard',[py,'tools/smoke.py','--manifest','tests/os9_input_cases.json','--target','os9','--os9-profile','nitros9-l1','--os9-profile','nitros9-l2','--os9-profile','tandy-l2','--os9-profile','tandy-l2-beta','--os9-profile','tandy-windowing','--results-dir',out/'os9-keyboard'])
 stage('cargo-example',[py,'tools/test_firmware_example.py','--output',out/'cargo-example'])
 stage('std-devices',[py,'tools/test_std_os9.py','--manifest','tests/std/os9_devices.json','--profile','nitros9-l2','tandy-l2','tandy-l2-beta','tandy-windowing','--output',out/'std-devices','--jobs',a.jobs])
 stage('audit-std-devices',[py,'tools/report_std_os9.py',out/'std-devices','--output',out/'std-devices-report.json'])
 stage('legacy-irq',[py,'tools/smoke.py','--manifest','tests/runtime_cases.json','--case','runtime_irq','--target','rom','--reuse-rom','--results-dir',out/'legacy-irq'])
 stage('mutation-controls',[py,'tools/mutate_interrupts.py','--output',out/'mutations'])
 stage('keyboard-mutation',[py,'tools/mutate_os9_input.py','--output',out/'keyboard-mutation'])
 # Enumerate the required matrix explicitly. Missing result files must fail;
 # discovering whatever happened to be generated is not a coverage oracle.
 try:
  firmware=json.loads((ROOT/'tests/firmware_cases.json').read_text())
  combined=json.loads((ROOT/'tests/interrupt_stress.json').read_text())
  queries=json.loads((ROOT/'tests/os9_devices.json').read_text())
  keyboard=json.loads((ROOT/'tests/os9_input_cases.json').read_text())
  legacy=[c for c in json.loads((ROOT/'tests/runtime_cases.json').read_text())if c['id']=='runtime_irq']
  profiles=['os9','nitros9-l2','tandy-l2','tandy-l2-beta','tandy-windowing']
  matrix=[('rom',['rom'],firmware),('decb',['decb'],[c for c in firmware if c['id']!='runtime_interrupt_preservation']),
          ('os9',profiles,queries),('combined-rom',['rom'],combined),
          ('combined-decb',['decb'],[c for c in combined if c['id']=='runtime_irq_driver_interleave']),
          ('os9-keyboard',profiles,keyboard),('legacy-irq',['rom'],legacy)]
  configs=[]
  for name,targets,cases in matrix:
   for target in targets:
    for case in cases:
     for opt in ['0','2']:
      path=out/name/target/case['id']/('O'+opt)/'result.json'
      result=json.loads(path.read_text());vectors=result['vectors']
      assert result['host']=='PASS' and result['status']=='PASS',str(path)
      assert [(v['input'],v['expected'])for v in vectors]==[(v['input'],v['expected'])for v in case['vectors']],str(path)
      assert all(v['status']=='PASS'and v['verified']and v['actual']==v['expected']for v in vectors),str(path)
      if name=='os9-keyboard':
       assert all(v['resources']['keyboard_protocol_complete']and [e['phase']for e in v['resources']['external_keyboard_events']]==list(range(1,8))for v in vectors),str(path)
      configs.append(dict(suite=name,id=result['id'],target=result['target'],opt=opt,vectors=len(vectors),result=str(path.relative_to(out))))
  from driver_ir import volatile_guards
  canaries=[]
  for suite,target,name,size,offsets in [
      ('combined-rom','rom','runtime_irq_firq_lifecycle',68,[0,1,66,67]),
      ('combined-rom','rom','runtime_irq_driver_interleave',36,[0,1,34,35]),
      ('combined-decb','decb','runtime_irq_driver_interleave',36,[0,1,34,35])]:
   canaries.append(dict(suite=suite,id=name,**volatile_guards((out/suite/target/name/'O2/regression.ll').read_text(),size,offsets)))
  std=json.loads((out/'std-devices/summary.json').read_text())
  cargo=json.loads((out/'cargo-example/summary.json').read_text())
  assert std['status']=='PASS'and len(std['results'])==16 and all(r['verified']for r in std['results'])
  assert cargo['status']=='PASS'and len(cargo['checks'])==4
  evidence=dict(status='PASS',configurations=len(configs),verified_vectors=sum(c['vectors']for c in configs),checks=configs,
                std_configurations=len(std['results']),cargo_executions=len(cargo['checks']),optimized_canary_checks=canaries,
                mutation_controls={name:json.loads((out/path/'summary.json').read_text())for name,path in [('interrupts-and-axis','mutations'),('keyboard','keyboard-mutation')]},
                compiler_llvm_sha256=hashlib.sha256((ROOT/'build/llvm/lib/libLLVM.so.24.0git').read_bytes()).hexdigest(),input_emulator=json.loads((ROOT/'build/xroar-input/manifest.json').read_text()))
 except Exception:
  persist('FAIL');raise
 (out/'execution.json').write_text(json.dumps(evidence,indent=2)+'\n');persist('PASS');print('VERIFIED',evidence['configurations'],'configurations,',evidence['verified_vectors'],'vectors')
if __name__=='__main__':main()
