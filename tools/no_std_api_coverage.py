"""Typed, case-specific API witnesses; no module-wide execution inference."""
import json
import os
from pathlib import Path
from std_api_inventory import invoke
from test_no_std import ROOT, sha, audit_smoke


def reachable_calls(calls, roots):
    reachable = set(roots)
    while True:
        added = {c['callee'] for c in calls if c['owner'] in reachable and c['local']}
        if added <= reachable:
            break
        reachable |= added
    return [c for c in calls if c['owner'] in reachable and not c['local'] and c['public']]


def bind_calls(calls, claims):
    """A concrete typed direct call plus an explicit assertion witness is required."""
    bound=[]
    for claim in claims:
        if not claim.get('witness'):
            raise ValueError('missing runtime witness')
        matches=[c for c in calls if c['callee']==claim['callee']]
        if not matches:
            raise ValueError('claim has no reachable typed call: '+claim['callee'])
        for call in matches:
            bound.append(dict(call, witness=claim['witness'],export_paths=claim.get('export_paths')))
    return bound


def audit_evidence(evidence, catalog):
    selected={c['id'] for c in catalog}
    records=[r for r in evidence['cases'] if r['id'] in selected]
    audited=[]
    manifests={c['id']:c.get('manifest','tests/no_std_api_execution.json') for c in catalog}
    for folder,profile,manifest in {(str(Path(r['evidence']).parents[2]),r['profile'],manifests[r['id']]) for r in records}:
        rows,sources,_,_=audit_smoke(Path(folder),ROOT/manifest,None,profile)
        audited += [r for r in rows if r['id'] in selected]
        if any(evidence['source_sha256'].get(n)!=v for n,v in sources.items()):
            raise ValueError('execution source fingerprint differs')
    key=lambda r:(r['id'],r['profile'],r['opt'])
    if sorted(records,key=key)!=sorted(audited,key=key):
        raise ValueError('execution records differ from raw audited results')
    if not records:raise ValueError('missing execution records')


def capture(driver, out, evidence, catalog):
    all_rows={}
    specs={}
    for manifest in {c.get('manifest','tests/no_std_api_execution.json') for c in catalog}:
        specs.update({s['id']:s for s in json.loads((ROOT/manifest).read_text())})
    for platform in ('decb','os9'):
        rows=[]
        for binding in catalog:
            if platform not in binding.get('targets',['decb','os9']):
                continue
            records=[r for r in evidence['cases'] if r['id']==binding['id'] and r['target']==platform]
            expected={('hdbdos',o) for o in ('0','2')} if platform=='decb' else {(p,o) for p in ('nitros9-l1','nitros9-l2') for o in ('0','2')}
            if {(r['profile'],r['opt']) for r in records} != expected:
                raise ValueError('incomplete execution matrix '+platform+'/'+binding['id'])
            record=next(r for r in records if r['opt']=='2')
            case=Path(record['evidence']); spec=specs[binding['id']]
            if binding.get('native_probes',[])!=spec.get('native_probes',[]):
                raise ValueError('native root/probe binding changed')
            if binding.get('roots',['run'])!=['run'] and not spec.get('native_probes'):
                raise ValueError('extra execution roots require an independent native probe')
            if sha(case/'case.rs')!=evidence['source_sha256'][spec.get('source','tests/cases/'+spec['id']+'.rs')]:
                raise ValueError('typed analysis/executed source differs')
            folder=out/platform/binding['id'];folder.mkdir(parents=True)
            cmd=[driver,'-Zunstable-options','-Zcrate-attr=no_std','--edition=2024','--crate-type=rlib','--crate-name=api_case',
                 '--target',ROOT/f'targets/mc6809-unknown-{platform}.json','--sysroot',ROOT/'build/sysroot','-Cpanic=abort',
                 '--out-dir',folder]
            for feature in spec.get('rust_features',[]):cmd+=['-Zcrate-attr=feature('+feature+')']
            if 'runtime_library' in spec['requires']:
                cmd+=['--extern=coco_runtime='+str(case/'libcoco_runtime.rlib'),'-Ldependency='+str(case)]
            if spec.get('rust_verifier'):
                cmd+=['--extern=api_verifier='+str(case/'libapi_verifier.rlib')]
            cmd+=[case/'case.rs']
            case_calls=invoke(cmd,folder/'analysis.log',dict(os.environ,RUSTC_BOOTSTRAP='1',COCO_API_CALLS='1'))
            calls=reachable_calls(case_calls,binding.get('roots',['run']))
            helper_roots=binding.get('helper_roots',[])
            if helper_roots:
                helper_source=spec.get('rust_verifier')
                if not helper_source:raise ValueError('typed helper roots require a rust_verifier in the execution manifest')
                if evidence['source_sha256'].get(helper_source)!=sha(ROOT/helper_source):
                    raise ValueError('typed helper source differs from audited execution helper')
                for helper in helper_roots:
                    if not any(c['callee'].endswith('::'+helper) for c in calls):
                        raise ValueError('executed test does not reach helper entry: '+helper)
                helper_output=folder/'api-verifier-analysis';helper_output.mkdir()
                helper_cmd=[driver,'-Zunstable-options','-Zcrate-attr=no_std','--edition=2024','--crate-type=rlib',
                    '--crate-name=api_verifier','--target',ROOT/f'targets/mc6809-unknown-{platform}.json',
                    '--sysroot',ROOT/'build/sysroot','-Cpanic=abort','-Copt-level=z','--out-dir',helper_output,
                    ROOT/helper_source]
                helper_calls=invoke(helper_cmd,folder/'helper-analysis.log',dict(os.environ,RUSTC_BOOTSTRAP='1',COCO_API_CALLS='1'))
                helper_entries=reachable_calls(helper_calls,helper_roots)
                for helper in helper_roots:
                    helper_calls_for_entry=[c for c in case_calls if c['callee'].endswith('::'+helper)]
                    if not helper_calls_for_entry:raise ValueError('test call graph lacks adapter edge: '+helper)
                calls += helper_entries
            (folder/'calls.json').write_text(json.dumps(calls,indent=2)+'\n')
            selected=bind_calls(calls,binding['claims'])
            rows += [dict(c,case=binding['id'],executions=records) for c in selected]
        all_rows[platform]=rows
    return all_rows


def qualify_exports(exports, calls):
    by_hash={}
    for call in calls:
        for h in {call['callee_hash'],call.get('trait_item_hash')} - {None}:
            by_hash.setdefault(h,[]).append(call)
    result={}
    for row in exports:
        matched=[c for c in by_hash.get(row.get('def_path_hash'),[]) if c.get('export_paths') is None or row['path'] in c['export_paths']]
        if matched:result[row['path']]=matched
    return result
