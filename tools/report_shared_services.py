#!/usr/bin/env python3
"""Audit shared-service executions and current source hashes; count verified work."""
import argparse,hashlib,json
from pathlib import Path
from os9 import PROFILES
ROOT=Path(__file__).resolve().parents[1]
def report(folder):
 cache={}
 def sha(path):
  path=Path(path)
  if path not in cache:cache[path]=hashlib.sha256(path.read_bytes()).hexdigest()
  return cache[path]
 def read(path):return json.loads(Path(path).read_text())
 def require(ok,message):
  if not ok:raise RuntimeError(message)
 campaign=read(folder/'summary.json');require(all(s['status']=='PASS'for s in campaign['stages']),'campaign has a failed stage')
 mandatory={'unit','backend','runtime-decb','std-decb','audit-decb','runtime-hdbdos','std-hdbdos','audit-hdbdos','runtime-nitros9-l1','runtime-nitros9-l2','std-os9-behavior','audit-os9-behavior','std-os9-context','audit-os9-context','legacy-decb','legacy-nitros9-l1','legacy-nitros9-l2','mutation','api'}
 require(mandatory<={s['name']for s in campaign['stages']},'campaign missing stages')
 native=[];standard=[]
 for name,platform,profile,manifest in [('runtime-decb','decb',None,'tests/shared_services.json'),('runtime-hdbdos','decb',None,'tests/shared_services.json'),('runtime-nitros9-l1','os9','nitros9-l1','tests/shared_services.json'),('runtime-nitros9-l2','os9','nitros9-l2','tests/shared_services.json'),('legacy-decb','decb',None,'tests/services.json'),('legacy-nitros9-l1','os9','nitros9-l1','tests/services.json'),('legacy-nitros9-l2','os9','nitros9-l2','tests/services.json')]:
  result_id=PROFILES[profile]['result_id']if profile else platform
  specs={s['id']:s for s in read(ROOT/manifest)if platform in s.get('targets',['decb','os9'])}
  rows=read(folder/name/(result_id+'-summary.json'))
  require({(r['id'],r['optimization'])for r in rows}=={(s,o)for s in specs for o in ['0','2']},name+' missing configurations')
  require(len(rows)==len(specs)*2,name+' duplicate configurations')
  for row in rows:
   spec=specs[row['id']];require(row['status']=='PASS'and row['host']=='PASS',name+' unverified case')
   require(sha(ROOT/spec.get('source','tests/cases/'+row['id']+'.rs'))==row['source_sha256'],name+' stale Rust source')
   require(sha(ROOT/'build/llvm/lib/libLLVM.so.24.0git')==row['compiler_llvm_sha256'],name+' stale LLVM')
   for source,digest in row['dependency_sha256'].items():require(sha(ROOT/source)==digest,name+' stale dependency '+source)
   vectors=spec.get('target_vectors',spec['vectors']);require(len(vectors)==len(row['vectors']),name+' missing vectors')
   for actual,expected in zip(row['vectors'],vectors):
    require(actual['verified']and actual['status']=='PASS'and actual['input']==expected['input']and actual['expected']==expected['expected']and actual['actual']==expected['expected'],name+' result mismatch')
   native.append(dict(suite=name,id=row['id'],opt=row['optimization'],executions=len(vectors)))
 for name in ['std-decb','std-hdbdos','std-os9-behavior','std-os9-context']:
  summary=read(folder/name/'summary.json');require(summary['status']=='PASS',name+' not PASS')
  for row in summary['results']:
   require(row['verified']and row['host']=='PASS',name+' unverified std')
   standard.append(dict(suite=name,id=row['id'],opt=row['opt'],profile=row.get('profile'),executions=1))
 mutation=read(folder/'mutation/summary.json');require(mutation['status']=='PASS','mutation undetected')
 api=read(folder/'api/inventory.json');require(api['status']=='PASS','API regression')
 return dict(status='PASS',scope='Emulated CoCo 1/2 DECB/HDB-DOS, NitrOS-9 I/II; ROM/III excluded; no physical qualification',native_configurations=len(native),std_configurations=len(standard),verified_target_executions=sum(r['executions']for r in native+standard),mutation_detected=True,api_removed_or_changed=sum(len(d['removed'])+len(d['changed'])for d in api['baseline_comparison'].values()),results=native+standard)
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('run',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args();d=report(a.run.resolve());a.output.write_text(json.dumps(d,indent=2)+'\n');print({k:v for k,v in d.items()if k!='results'})
if __name__=='__main__':main()
