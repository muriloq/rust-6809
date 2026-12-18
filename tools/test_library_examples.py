#!/usr/bin/env python3
"""Build complete bilingual-guide examples; execution is recorded separately."""
import argparse,concurrent.futures,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--jobs',type=int,default=3);p.add_argument('--case',action='append');a=p.parse_args()
 out=a.output.resolve()
 if out.exists():p.error('use a fresh output directory')
 out.mkdir(parents=True)
 specs=json.loads((ROOT/'tests/library_examples.json').read_text())
 if a.case:specs=[s for s in specs if s['id']in a.case]
 def build(job):
  spec,target=job;folder=out/spec['id']/target;folder.mkdir(parents=True)
  cmd=[sys.executable,str(ROOT/'tools/cargo_coco.py'),'--manifest-path',str(ROOT/spec['manifest']),'--target',target,'--release','--output',str(folder/'package')]
  if spec.get('all_ram'):cmd+=['--all-ram']
  if spec['console_buffer']:cmd+=['--console-buffer']
  if target=='os9':cmd+=['--features','os9-level2']
  with (folder/'build.log').open('w')as log:r=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
  row=dict(id=spec['id'],target=target,build='PASS'if r.returncode==0 else'FAIL',execution='NOT_RUN',interactive=spec['interactive'],command=cmd,
   source_sha256=hashlib.sha256((ROOT/spec['source']).read_bytes()).hexdigest())
  artifact=folder/'package'/('test.os9'if target=='os9'else'test.dsk')
  if artifact.exists():row['artifact_sha256']=hashlib.sha256(artifact.read_bytes()).hexdigest();row['artifact']=str(artifact)
  (folder/'result.json').write_text(json.dumps(row,indent=2)+'\n');print(spec['id'],target,row['build'],flush=True);return row
 jobs=[(s,t)for s in specs for t in s['targets']]
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs)as pool:rows=list(pool.map(build,jobs))
 (out/'summary.json').write_text(json.dumps(dict(status='PASS'if all(r['build']=='PASS'for r in rows)else'FAIL',results=rows),indent=2)+'\n')
 return 0 if all(r['build']=='PASS'for r in rows)else 1
if __name__=='__main__':raise SystemExit(main())
