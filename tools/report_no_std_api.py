#!/usr/bin/env python3
"""Publish the bounded no_std increment record from retained audited artifacts."""
import argparse,json,re
from pathlib import Path
from test_no_std import ROOT,sha


def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 run=a.run.resolve();summary=json.loads((run/'summary.json').read_text())
 if summary['status']!='PASS':raise ValueError('campaign is not PASS')
 for name,value in summary['input_sha256'].items():
  if sha(ROOT/name)!=value:raise ValueError('qualification inputs changed: '+name)
 inventory=json.loads((Path(summary['inventory'])/'summary.json').read_text())
 mutation=json.loads((Path(summary['mutation'])/'summary.json').read_text())
 if inventory['status']!='PASS'or mutation['status']!='PASS':raise ValueError('incomplete qualification')
 for name,value in inventory['source_sha256'].items():
  if sha(ROOT/name)!=value:raise ValueError('inventory inputs changed: '+name)
 specs=json.loads((ROOT/'tests/no_std_api_execution.json').read_text())
 units=re.search(r'Ran (\d+) tests', (run/'unit.log').read_text())
 if not units or not (run/'unit.log').read_text().rstrip().endswith('OK'):raise ValueError('missing unit evidence')
 result=dict(summary,units=int(units[1]),llvm_sha256=inventory['driver']['llvm_sha256'],pins=inventory['pins'],
   scope='Bounded no_std uses on HDB-DOS/CoCo 1-2 and NitrOS-9 I/CoCo 1-2, II/CoCo 3; no physical hardware execution, ROM or Level III',
   raw_run=str(run),raw_summary_sha256=sha(run/'summary.json'),
   new_cases=[dict(id=s['id'],source=s['source'],vectors=len(s['vectors']),inputs=[v['input']for v in s['vectors']])for s in specs],
   per_profile={profile:dict(configurations=len(specs)*2,target_executions=sum(len(s['vectors'])for s in specs)*2)for profile in ['hdbdos','nitros9-l1','nitros9-l2']},
   api_inventory={t:{k:r[k]for k in ['entries','bounded_cases_executed','not_qualified','typed_call_sites','typed_api_identities','typed_calls_without_export']}for t,r in inventory['targets'].items()},
   compile_probes={t:[{k:p[k]for k in ['id','status','execution_status']}for p in r['probes']]for t,r in inventory['targets'].items()},
   negative_controls=mutation,
   limits=['Bounded concrete types/vectors only; aliases are not independent functions or a completeness percentage',
           'Explicit reachable typed calls only; implicit trait/drop calls and closure callees are not exhaustively enumerated',
           'Layout constants checked as case observations, not counted as runtime functions',
           'O0 mutation drivers remain optnone; core/alloc dependencies, panic adapters and BTreeMap checker are optimized for size',
           'Native packed ABI C caller runs on 6809; host uses a Rust adapter',
           'No OOM/panic expansion, new SIMD/variadic ABI, native atomics or inline-asm support claimed'])
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2)+'\n')
 print('PASS record:',a.output)
if __name__=='__main__':main()
