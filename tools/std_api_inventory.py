#!/usr/bin/env python3
"""Inventory pinned std source declarations and actual CoCo compiler exports.

Actual exports/reexports/inherent methods/trait items/enum variants come from
rustc metadata. Reference syntax is parsed by that same Rust frontend, not a
regular-expression Rust parser. Conditional/unexpanded source remains explicit.
This inventory measures API presence, not successful code generation/execution.
"""
import argparse,collections,concurrent.futures,csv,hashlib,json,os,subprocess,sys
from pathlib import Path
from api_inventory_compare import fingerprint,compare,normalize_source_signature,eval_cfg
ROOT=Path(__file__).resolve().parents[1]

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def invoke(cmd,log,env):
    with log.open('w')as stderr:
        result=subprocess.run(list(map(str,cmd)),cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=stderr,text=True,timeout=180)
    if result.returncode:raise RuntimeError('compiler inspection failed; see '+str(log))
    return [json.loads(line)for line in result.stdout.splitlines()if line.strip()]

def build_driver(out):
    compiler=ROOT/'.tools/bootstrap/bin/rustc'
    metadata=ROOT/'build/rust/host/stage0-sysroot/lib/rustlib/x86_64-unknown-linux-gnu/lib'
    if not list(metadata.glob('librustc_middle-*.rmeta')):raise RuntimeError('compiler development metadata missing; build the pinned compiler with tools/build.py')
    binary=out/'std-api-driver';source=ROOT/'tools/api/std_api_driver.rs'
    cmd=[compiler,'--edition=2024',source,'-L'+str(metadata),'-Lnative='+str(ROOT/'build/llvm/lib'),
         '-Clink-arg=-Wl,-rpath,'+str(ROOT/'build/rust/host/stage1/lib'),'-Clink-arg=-Wl,-rpath,'+str(ROOT/'build/llvm/lib'),'-o',binary]
    with (out/'driver-build.log').open('w')as log:subprocess.run(list(map(str,cmd)),cwd=ROOT,env=dict(os.environ,RUSTC_BOOTSTRAP='1'),stdout=log,stderr=log,check=True,timeout=180)
    llvm_library=Path(os.environ.get('COCO_LLVM_LIBRARY',ROOT/'build/llvm/lib/libLLVM.so.24.0git')).resolve()
    return binary,dict(command=list(map(str,cmd)),source_sha256=sha(source),bootstrap_sha256=sha(compiler),rustc_driver_sha256=sha(next((ROOT/'build/rust/host/stage1/lib').glob('librustc_driver-*.so'))),llvm_sha256=sha(llvm_library))

def absolute(module,source):
    parts=source.split('::');base=module.split('::')
    if parts[0]=='crate':return '::'.join(['std']+parts[1:])
    if parts[0]=='self':return '::'.join(base+parts[1:])
    if parts[0]=='super':
        while parts and parts[0]=='super':parts.pop(0);base.pop()
        return '::'.join(base+parts)
    if parts[0] in ('core','alloc','alloc_crate','std'):
        if parts[0]=='alloc_crate':parts[0]='alloc'
        return '::'.join(parts)
    return module+'::'+source

def namespace(kind):
    if kind=='Field':return 'field'
    if kind.startswith('Macro'):return 'macro'
    if kind in ('Mod','Struct','Enum','Union','Trait','TyAlias','TraitAlias','ForeignTy','AssocTy','Variant','PrimitiveOrBuiltin'):return 'type'
    if kind in ('Fn','Const','AssocFn','AssocConst')or kind.startswith(('Static','Ctor(')):return 'value'
    return 'unresolved'

def reference_exports(records,external):
    """Resolve explicit public source exports; retain unresolved macro branches."""
    declarations=collections.defaultdict(list);children=collections.defaultdict(set);uses=collections.defaultdict(list)
    signatures=collections.defaultdict(list);aliases={}
    for row in records:
        if row['record']=='signature':signatures[row['path']].append(row['signature'])
        elif row['record']=='alias':aliases[row['path']]=absolute(row['module'],row['target'])
    for row in records:
        if row['record']=='declaration':
            row={**row,'source_signatures':signatures.get(row['path'],[])}
            declarations[row['path']].append(row);children[row['path'].rsplit('::',1)[0]].add(row['path'])
        elif row['record']=='use':uses[row['module']].append(row)
    for row in external:
        if row['hidden']:continue
        path=row['path'];declarations[path].append(dict(record='declaration',path=path,kind=row['kind'],public=True,attrs='',external_metadata=True))
        children[path.rsplit('::',1)[0]].add(path)
    for _ in range(len(uses)+1):
        changed=False
        for module,rows in list(uses.items()):
            for row in rows:
                if row['glob']:continue
                target=module+'::'+row['alias'];src=absolute(module,row['source'])
                if target not in declarations and src in declarations:
                    declarations[target]=[{**r,'path':target,'attrs':r.get('attrs','')+'\n'+row.get('attrs','')}for r in declarations[src]]
                    changed=True
                    if src in aliases:aliases[target]=aliases[src]
                    else:aliases[target]=src
        if not changed:break
    found=collections.defaultdict(list);unresolved=[]
    def visit(logical,canonical,ancestors,attrs=''):
        if canonical in ancestors:return
        ancestors=ancestors|{canonical}
        for child in sorted(children[canonical]):
            for row in declarations[child]:
                if not row['public'] or any(line.strip()=='#[doc(hidden)]'for line in row.get('attrs','').splitlines()):continue
                target=logical+'::'+child.rsplit('::',1)[1]
                item={**row,'path':target,'canonical':child,'attrs':attrs+'\n'+row.get('attrs','')}
                found[target].append(item)
                if row['kind']in ('Mod','Struct','Enum','Union','Trait','TyAlias'):
                    visit(target,child,ancestors,item['attrs'])
        if canonical in aliases:visit(logical,aliases[canonical],ancestors,attrs)
        for row in uses[canonical]:
            if not row['public'] or any(line.strip()=='#[doc(hidden)]'for line in row.get('attrs','').splitlines()):continue
            src=absolute(canonical,row['source']);attr=attrs+'\n'+row.get('attrs','')
            if row['glob']:
                if src in children or src in uses:visit(logical,src,ancestors,attr)
                else:unresolved.append({**row,'logical_module':logical,'resolved_source':src})
            else:
                target=logical+'::'+row['alias'];matches=declarations.get(src,[])
                if not matches:
                    # Still record this public reexport path. Its target kind
                    # and nested APIs cannot be inferred from unexpanded syntax.
                    found[target].append(dict(path=target,kind='UnresolvedReexport',canonical=src,attrs=attr,source=row.get('source_file'),reference_unresolved=True))
                    unresolved.append({**row,'logical_module':logical,'resolved_source':src});continue
                for match in matches:
                    found[target].append({**match,'path':target,'canonical':src,'attrs':attr+'\n'+match.get('attrs','')})
                    if match['kind']in ('Mod','Struct','Enum','Union','Trait','TyAlias'):visit(target,src,ancestors,attr)
    visit('std','std',set())
    return found,unresolved

def classify(path,reference,actual,target,rules,cfg=None):
    present=actual.get(path,[])
    if present:
        status='DECLARED';reason='Compiler-resolved public API; codegen/runtime semantics not inferred.'
        matching=[r for r in rules if target in r['targets']and(path==r['prefix']or path.startswith(r['prefix']+'::'))]
        if matching:
            rule=max(matching,key=lambda r:len(r['prefix']));status=rule['status'];reason=rule['reason']+' Evidence: '+rule['evidence']
        return status,reason
    if not reference:return 'UNMATCHED_TARGET','No resolved reference source export matched this target declaration.'
    attrs='\n'.join(r.get('attrs','')for r in reference)
    if cfg is not None:
        branch_values=[]
        for row in reference:
            values=[eval_cfg(json.loads(line.removeprefix('//__inventory_cfg ')),cfg)for line in row.get('attrs','').splitlines()if line.startswith('//__inventory_cfg ')]
            branch_values.append(False if False in values else None if None in values else True)
        if branch_values and all(v is False for v in branch_values):return 'TARGET_NOT_APPLICABLE','rustc-parsed cfg expressions exclude every known branch for this target.'
        if branch_values and all(v is True for v in branch_values):
            attrs='\n'.join(line for line in attrs.splitlines()if not line.lstrip().startswith(('#[cfg(', '#![cfg(')))

    if any(line.lstrip().startswith(('#[cfg(', '#![cfg('))for line in attrs.splitlines()):return 'CONDITIONAL_NOT_EXPORTED','Reference has cfg or a gating cfg_attr; source analysis does not assert that branch applies to this target.'
    if all(r.get('reference_unresolved')for r in reference):return 'UNRESOLVED_REFERENCE','Public source reexport target needs macro/cfg/type resolution; not counted as implemented or missing.'
    return 'NOT_EXPORTED','Reference public declaration exists; this logical path is not exported by the target std.'

def compile_probes(out,actual):
    specs=json.loads((ROOT/'tools/api/probes.json').read_text());reports=[]
    compiler=ROOT/'build/rust/host/stage1/bin/rustc'
    for platform,rows in actual.items():
        paths={r['path'] for r in rows if not r['hidden']}
        for spec in specs:
            folder=out/'probes'/platform/spec['id'];folder.mkdir(parents=True)
            source=folder/'probe.rs';source.write_text('#![no_std]\n#![feature(std_decb)]\nextern crate std;\n'+spec['body']+'\n')
            cmd=[str(compiler),'-Zunstable-options','--edition=2024','--crate-name=api_probe','--crate-type=lib','--emit=metadata','-Cpanic=abort','--error-format=json',
                 '--target',str(ROOT/('targets/mc6809-unknown-'+platform+'.json')),'--sysroot',str(ROOT/('build/std'if platform=='decb'else'build/std-os9')/'sysroot'),str(source),'--out-dir',str(folder)]
            result=subprocess.run(cmd,capture_output=True,text=True,env=dict(os.environ,RUSTC_BOOTSTRAP='1'),timeout=60)
            (folder/'diagnostics.jsonl').write_text(result.stderr)
            errors=[json.loads(line)for line in result.stderr.splitlines()if line.startswith('{')]
            errors=[e for e in errors if e.get('level')=='error'and e.get('code')]
            codes=[e['code']['code']for e in errors]
            if result.returncode==0:resolved=True
            elif codes and all(code in ['E0432','E0433','E0599']for code in codes):resolved=False
            else:raise RuntimeError('API probe failed for a reason other than absence: '+str(folder))
            if resolved!=(spec['path']in paths):raise RuntimeError('metadata/probe disagreement: '+str(folder))
            reports.append(dict(platform=platform,id=spec['id'],path=spec['path'],resolved=resolved,codes=codes,command=cmd,signature_contract=spec.get('signature_contract',False)))
    return reports

def compiler_self_test(driver,out,env):
    """Exercise aliases, cfg expansion, macros and anonymous trait items."""
    folder=out/'self-test';folder.mkdir()
    source=ROOT/'tests/compiler/api-inventory.rs'
    target=ROOT/'targets/mc6809-unknown-os9.json'
    flags=['-Zunstable-options','--edition=2024','--target',target,'--sysroot',ROOT/'build/std-os9/sysroot','--crate-type=lib','-Cpanic=abort','--emit=metadata']
    command=[ROOT/'build/rust/host/stage1/bin/rustc',*flags,'--crate-name=inventory_fixture',source,'--out-dir',folder]
    invoke(command,folder/'fixture.log',env)
    consumer=folder/'consumer.rs';consumer.write_text('#![no_std]\nextern crate inventory_fixture;\n')
    rows=invoke([driver,*flags,'--extern','inventory_fixture='+str(folder/'libinventory_fixture.rmeta'),consumer,'--out-dir',folder],folder/'actual.log',dict(env,COCO_API_CRATES='inventory_fixture'))
    paths={r['path']for r in rows if not r['hidden']}
    for suffix in ['Alias','Alias::visible','IteratorFactory::values','generated','ordinary_attribute','Fields::visible','Tuple::0','FieldAlias::get','FieldAlias::visible','Byte::wrapping_add','Payload::Named::code','Payload::Tuple::0']:
        if 'inventory_fixture::'+suffix not in paths:raise RuntimeError('compiler inventory lost '+suffix)
    for suffix in ['disabled','conditional_attribute','hidden','private_function','Alias::secret','Fields::secret','Tuple::1','FieldAlias::secret','Payload::Hidden','Payload::Hidden::secret','Payload::Disabled','Payload::Disabled::secret']:
        if 'inventory_fixture::'+suffix in paths:raise RuntimeError('compiler inventory exposed '+suffix)
    env_kinds={namespace(r['kind'])for r in rows if r['path']=='inventory_fixture::env'}
    if env_kinds!={'macro'}:raise RuntimeError('macro/module namespaces conflated')
    parsed=invoke([driver,*flags,source,'--out-dir',folder],folder/'source.log',dict(env,COCO_API_SOURCE_NAMESPACE='std'))
    refs,_=reference_exports(parsed,[])
    if 'std::Payload::Hidden::secret'in refs:raise RuntimeError('hidden enum fields leaked into reference exports')
    if not any(r['record']=='unexpanded_macro'for r in parsed):raise RuntimeError('macro coverage not recorded')
    for suffix,status in [('disabled','CONDITIONAL_NOT_EXPORTED'),('conditional_attribute','CONDITIONAL_NOT_EXPORTED'),('ordinary_attribute','NOT_EXPORTED')]:
        if classify('std::'+suffix,refs['std::'+suffix],{},'os9',[])[0]!=status:raise RuntimeError('incorrect cfg classification: '+suffix)
    # Compile an altered fixture privately: a real return-type change must be
    # detected by the same metadata fingerprints used for the CI baseline.
    changed=folder/'changed';changed.mkdir();altered=changed/'fixture.rs'
    altered.write_text(source.read_text().replace('pub fn get(&self)->u16 { self.visible }','pub fn get(&self)->u32 { self.visible as u32 }').replace('fn bounded<T:Clone>', 'fn bounded<T:Clone+Default>').replace('pub const fn constant_api','pub fn constant_api'))
    invoke([ROOT/'build/rust/host/stage1/bin/rustc',*flags,'--crate-name=inventory_fixture',altered,'--out-dir',changed],changed/'fixture.log',env)
    changed_rows=invoke([driver,*flags,'--extern','inventory_fixture='+str(changed/'libinventory_fixture.rmeta'),consumer,'--out-dir',changed],changed/'actual.log',dict(env,COCO_API_CRATES='inventory_fixture'))
    def fixture_fingerprint(items):return fingerprint([{**r,'path':r['path'].replace('inventory_fixture::','std::',1)}for r in items],namespace)
    delta=compare(fixture_fingerprint(rows),fixture_fingerprint(changed_rows))
    if not {'std::Fields::get|value','std::FieldAlias::get|value','std::bounded|value','std::constant_api|value'}<=set(delta['changed']):raise RuntimeError('real signature mutation escaped detection')
    (folder/'result.json').write_text(json.dumps(dict(status='PASS',signature_mutation=delta,actual=rows,reference=parsed),indent=2)+'\n')
    return dict(status='PASS',source_sha256=sha(source))

def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--jobs',type=int,default=4);p.add_argument('--execution-evidence',type=Path);p.add_argument('--baseline',type=Path);p.add_argument('--write-baseline',type=Path);a=p.parse_args()
    if a.baseline and a.write_baseline:p.error('--baseline and --write-baseline are mutually exclusive')
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    env=dict(os.environ,RUSTC_BOOTSTRAP='1');driver,driver_info=build_driver(out)
    self_test=compiler_self_test(driver,out,env)
    target=ROOT/'targets/mc6809-unknown-os9.json';base=[driver,'--crate-name=api_reference','-Zunstable-options','--edition=2024','--target',target,'--crate-type','lib','-Cpanic=abort']
    probe=out/'probe.rs';probe.write_text('#![no_std]\nextern crate std;\n')
    actual={};provenance={}
    for platform in ['decb','os9']:
        sysroot=ROOT/('build/std'if platform=='decb'else'build/std-os9')/'sysroot'
        built=json.loads((sysroot.parent/'build.json').read_text())
        for name,expected in built['source_sha256'].items():
            if sha(ROOT/name)!=expected:raise RuntimeError('stale std sysroot; rebuild '+platform+': '+name)
        command=[driver,'-Zunstable-options','-Zcrate-attr=feature(std_decb)','--edition=2024','--target',ROOT/('targets/mc6809-unknown-'+platform+'.json'),'--sysroot',sysroot,'--crate-type','lib','-Cpanic=abort','--emit=metadata',probe,'--out-dir',out]
        rows=invoke(command,out/(platform+'-exports.log'),env)
        (out/(platform+'-exports.jsonl')).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n'for r in rows))
        actual[platform]=rows;lib=sysroot/'lib/rustlib'/('mc6809-unknown-'+platform)/'lib'
        provenance[platform]=dict(command=list(map(str,command)),sources=built['source_sha256'],libraries={f.name:sha(f)for f in lib.glob('*.rlib')})
    reference_root=ROOT/'.sources/rust/library/std/src'
    reference_dir=out/'reference';reference_dir.mkdir()
    def parse(job):
        file,namespace=job;rel=file.relative_to(reference_root);log=reference_dir/(str(rel).replace('/','_')+'.log')
        rows=invoke([*base,file],log,dict(env,COCO_API_SOURCE_NAMESPACE=namespace))
        for row in rows:row['source_file']=str(file.relative_to(ROOT))
        return rows
    root_rows=parse((reference_root/'lib.rs','std'))
    root_names={r['path'].split('::')[1]for r in root_rows if r['record']=='declaration'and r.get('public')and r['kind']=='Mod'}
    files=[]
    for file in sorted(reference_root.rglob('*.rs')):
        rel=file.relative_to(reference_root);parts=list(rel.parts)
        if file.name=='lib.rs' or any(part in ['tests','benches']for part in parts)or file.stem in ['tests','test']:continue
        first=parts[0]if len(parts)>1 else file.stem
        if first not in root_names:continue
        module_parts=parts[:-1]+([]if file.stem=='mod'else[file.stem]);files.append((file,'std::'+'::'.join(module_parts)))
    records=list(root_rows)
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs)as pool:
        for rows in pool.map(parse,files):records.extend(rows)
    (out/'reference-declarations.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n'for r in records))
    reference_hashes={str(f.relative_to(ROOT)):sha(f)for f,_ in [(reference_root/'lib.rs','std'),*files]}
    rules=json.loads((ROOT/'tools/api/semantics.json').read_text())['rules']
    for rule in rules:
        if not(ROOT/rule['evidence']).is_file() or sha(ROOT/rule['evidence'])!=rule['evidence_sha256']:raise RuntimeError('semantic evidence changed; review tools/api/semantics.json: '+rule['evidence'])
    runtime_evidence=[]
    behavior_map=json.loads((ROOT/'tools/api/behavior.json').read_text())
    if a.execution_evidence:
        current_specs={c['id']:c for name in ['behavior.json','os9_services.json']for c in json.loads((ROOT/'tests/std'/name).read_text())}
        evidence=json.loads(a.execution_evidence.read_text())
        if evidence['status']!='PASS':raise RuntimeError('behavior evidence is not PASS')
        for check in evidence['checks']:
            spec=current_specs[check['id']]
            if check['source']!=spec['source']or hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest()!=check['case_sha256']:raise RuntimeError('behavior manifest changed after execution')
            if not check['verified']or sha(ROOT/check['source'])!=check['source_sha256']:raise RuntimeError('stale behavior source')
            if sha(check['result_summary'])!=check['summary_sha256']or sha(check['audit_report'])!=check['audit_sha256']:raise RuntimeError('behavior audit changed')
            runtime_evidence.append(check)
    target_cfg={}
    for platform in actual:
        lines=subprocess.check_output([str(ROOT/'build/rust/host/stage1/bin/rustc'),'-Zunstable-options','--target',str(ROOT/('targets/mc6809-unknown-'+platform+'.json')),'--print=cfg'],env=env,text=True).splitlines()
        target_cfg[platform]={(line.split('=',1)[0],json.loads(line.split('=',1)[1])if '='in line else None)for line in lines}
    table=[];coverage={};modules=[]
    actual_source={}
    for platform in actual:
        source_root=ROOT/('build/std'if platform=='decb'else'build/std-os9')/'src'
        records_actual=[]
        overrides={}
        root_records=invoke([*base,source_root/'lib.rs'],reference_dir/(platform+'_root.log'),dict(env,COCO_API_SOURCE_NAMESPACE='std'))
        records_actual.extend(root_records)
        for row in root_records:
            if row['record']=='module_file':overrides[(source_root/row['filename']).resolve()]=row['path']
        for file in sorted(source_root.rglob('*.rs')):
            if file.name=='lib.rs':continue
            rel=file.relative_to(source_root);parts=list(rel.parts)
            if any(p in ['tests','benches','sys']for p in parts):continue
            ns=overrides.get(file.resolve(),'std::'+'::'.join(parts[:-1]+([]if file.stem=='mod'else[file.stem])))
            log=reference_dir/(platform+'_'+str(rel).replace('/','_')+'.log')
            parsed_file=invoke([*base,file],log,dict(env,COCO_API_SOURCE_NAMESPACE=ns))
            records_actual.extend(parsed_file)
            for row in parsed_file:
                if row['record']=='module_file':overrides[(file.parent/row['filename']).resolve()]=row['path']
        actual_source[platform]=reference_exports(records_actual,[r for r in actual[platform]if not r['path'].startswith('std::')])[0]

    for platform,rows in actual.items():
        external=[r for r in rows if not r['path'].startswith('std::')]
        refs,unresolved=reference_exports(records,external)
        exported=collections.defaultdict(list)
        for row in rows:
            if row['path'].startswith('std::')and not row['hidden']:exported[row['path']].append(row)
        coverage[platform]=dict(actual_public_paths=len(exported),reference_export_paths=len(refs),unresolved_reexports=len(unresolved),unexpanded_macro_calls=sum(r['record']=='unexpanded_macro'for r in records))
        (out/(platform+'-unresolved.json')).write_text(json.dumps(unresolved,indent=2)+'\n')
        keys={(p,namespace(r['kind']))for collection in [refs,exported]for p,items in collection.items()for r in items}
        for path,ns in sorted(keys):
            ref=[r for r in refs.get(path,[])if namespace(r['kind'])==ns]
            items=[r for r in exported.get(path,[])if namespace(r['kind'])==ns]
            status,reason=classify(path,ref,{path:items},platform,rules,target_cfg[platform])
            upstream_signatures=sorted({sig for r in ref for sig in r.get('source_signatures',[])})
            port_signatures=sorted({sig for r in actual_source[platform].get(path,[])for sig in r.get('source_signatures',[])})
            signature_status='UNRESOLVED'
            if upstream_signatures and port_signatures:
                signature_status='SOURCE_TEXT_MATCH'if {normalize_source_signature(v)for v in upstream_signatures}=={normalize_source_signature(v)for v in port_signatures}else'SOURCE_TEXT_DIFFERENCE_REVIEW'
            verified_cases=sorted({r['id']for r in runtime_evidence if r['platform']==platform and path in behavior_map.get(r['id'],[])})if items else[]
            table.append(dict(platform=platform,path=path,namespace=ns,status=status,reason=reason,execution_status='VERIFIED_BOUNDED_CASES'if verified_cases else'NOT_EXECUTED',verified_case_ids=verified_cases,signature_status=signature_status,upstream_signatures=upstream_signatures,port_signatures=port_signatures,actual_kinds=','.join(sorted({r['kind']for r in items})),reference_kinds=','.join(sorted({r['kind']for r in ref})),experimental=any('#[unstable' in r.get('attrs','')for r in ref)))
        for name in sorted(root_names):modules.append(dict(platform=platform,module='std::'+name,present=any(r['kind']=='Mod'for r in exported.get('std::'+name,[]))))
    with (out/'inventory.csv').open('w',newline='')as f:
        writer=csv.DictWriter(f,fieldnames=list(table[0]));writer.writeheader();writer.writerows(table)
    counts={p:dict(collections.Counter(r['status']for r in table if r['platform']==p))for p in actual}
    probes=compile_probes(out,actual)
    report=dict(status='PASS',execution_evidence=runtime_evidence,self_test=self_test,compile_probes=probes,scope='Compiler-resolved API surface, not implementation correctness or complete upstream compatibility',driver=driver_info,pins=json.loads((ROOT/'toolchain.lock.json').read_text()),provenance=provenance,reference_sha256=reference_hashes,policy_sha256=sha(ROOT/'tools/api/semantics.json'),probes_sha256=sha(ROOT/'tools/api/probes.json'),reference_files=len(files)+1,coverage=coverage,counts=counts,modules=modules,entries=table,
                limitations=['Reference macros/cfg are not fully expanded; transitive explicit aliases are resolved, remaining target-conditional declarations stay explicit.','Public fields and ADT/primitive/slice alias members are included; alias generic parameters retain defining-item metadata signatures. Source signature spelling is a review aid, not type equivalence. Complete trait implementations and primitive methods remain outside this comparison.','Semantic annotations are reviewed policy with source evidence, not inferred from API presence.'])
    snapshot=dict(schema=3,compiler=driver_info['rustc_driver_sha256'],targets={p:fingerprint(rows,namespace)for p,rows in actual.items()})
    (out/'api-snapshot.json').write_text(json.dumps(snapshot,indent=2)+'\n')
    if a.write_baseline:a.write_baseline.write_text(json.dumps(snapshot,indent=2)+'\n')
    report['baseline_comparison']={}
    if a.baseline:
        previous=json.loads(a.baseline.read_text())
        if previous['schema']!=snapshot['schema']or previous['compiler']!=snapshot['compiler']:raise RuntimeError('API baseline compiler/schema differs; regenerate explicitly after review')
        report['baseline_comparison']={p:compare(previous['targets'][p],snapshot['targets'][p])for p in actual}
        if any(v['removed']or v['changed']for v in report['baseline_comparison'].values()):report['status']='API_REGRESSION'
    (out/'inventory.json').write_text(json.dumps(report,indent=2)+'\n')
    lines=['# CoCo std API inventory','','Generated from the pinned Rust source and actual compiler metadata. **DECLARED does not mean runtime-verified.**','','| Module | Disk BASIC | OS-9 |','|---|---|---|']
    for name in sorted(root_names):lines.append('| `std::'+name+'` | '+' | '.join('declared'if any(m['platform']==p and m['module']=='std::'+name and m['present']for m in modules)else'absent'for p in actual)+' |')
    lines+=['','## Classification counts','','| Status | Disk BASIC | OS-9 |','|---|---:|---:|']
    for status in sorted({s for count in counts.values()for s in count}):lines.append('| '+status+' | '+' | '.join(str(counts[p].get(status,0))for p in actual)+' |')
    lines+=['','Counts are per path and namespace; a macro and module with the same spelling are separate rows.','','Full item/method paths and reasons: [inventory.csv](inventory.csv) and [inventory.json](inventory.json).','','## Scope limits','',*['- '+s for s in report['limitations']]]
    (out/'inventory.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(status=report['status'],reference_files=len(files)+1,coverage=coverage,counts=counts)))
    if report['status']!='PASS':raise SystemExit(1)
if __name__=='__main__':main()
