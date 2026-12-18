#!/usr/bin/env python3
"""Combine verified library evidence while preserving separate build/run counts."""
import argparse
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def read(path):return json.loads(Path(path).read_text())
def require(condition,message):
    if not condition:raise SystemExit(message)

def main():
    p=argparse.ArgumentParser(__doc__)
    for name in ['console','builds','executions','layout','stack','output']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--kernels',type=Path,action='append',required=True)
    p.add_argument('--viewer',type=Path,action='append',required=True)
    a=p.parse_args();console=read(a.console/'summary.json');builds=read(a.builds/'summary.json');runs=read(a.executions/'summary.json')
    for name,data in [('console',console),('builds',builds),('executions',runs)]:require(data['status']=='PASS',name+' is not PASS')
    require(not console.get('host_only'),'host-only console evidence')
    expected_stages={'host','host-minimal','media-unit','decb','hdbdos','os9-core','ownership-api','keyboard','media-l1','display-l1','media-l2','display-l2'}
    require(expected_stages<={row['name']for row in console['stages']},'console qualification is incomplete')
    require(all(row['returncode']==0 for row in console['stages']),'a console stage failed')
    for row in console['results']:
        result=read(row['result']);require(result['status']=='PASS','failed console result')
        for name,digest in result.get('dependency_sha256',{}).items():
            require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,'changed dependency: '+name)
    build_keys={(row['id'],row['target'])for row in builds['results']}
    run_keys={(row['id'],row['target'])for row in runs['results']}
    require(build_keys==run_keys,'build/run coverage differs')
    for row in runs['results']:
        require(row.get('verified')and row['execution']=='PASS','unverified example '+row['id'])
        require(hashlib.sha256(Path(row['artifact']).read_bytes()).hexdigest()==row['artifact_sha256'],'example artifact changed')
    viewers=[read(folder/'result.json')for folder in a.viewer]
    require({row['columns']for row in viewers}=={32,40,42,51},'missing viewer column configuration')
    require(all(row['status']=='PASS'and row['verified']for row in viewers),'unverified viewer')
    kernels=[]
    for folder in a.kernels:
        for path in sorted(folder.glob('*/*/O2/result.json')):
            row=read(path);require(row['status']=='PASS'and all(v.get('verified')for v in row['vectors']),'unverified graphics kernel')
            kernels.append(dict(result=str(path),profile=row.get('os9_profile',row['target']),verified_executions=len(row['vectors'])))
    require(len(kernels)>=3,'missing graphics kernel profiles')
    stack=read(a.stack);require(stack['status']=='PASS','stack measurement failed')
    report=dict(status='PASS',console_configurations=console['configurations'],console_executions=console['verified_target_executions'],
        example_builds=len(builds['results']),example_executions=len(runs['results']),viewer_configurations=len(viewers),
        kernel_configurations=len(kernels),kernel_executions=sum(row['verified_executions']for row in kernels),
        layout=read(a.layout),stack=stack,evidence=dict(console=str(a.console),builds=str(a.builds),executions=str(a.executions),
            viewers=[str(folder)for folder in a.viewer],kernels=kernels),
        scope='Emulator verification; no physical CoCo hardware validation. Stack observations cover listed vectors, not an application-wide bound.')
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items()if k not in ['layout','stack','evidence']},indent=2))
if __name__=='__main__':main()
