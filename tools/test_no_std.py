#!/usr/bin/env python3
"""Current-compiler no_std qualification: HDB-DOS and NitrOS-9 I/II only."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import time
import traceback
from report_results import check_vectors
from stress_checks import check_case

ROOT=Path(__file__).resolve().parents[1]
PROFILES=['hdbdos','nitros9-l1','nitros9-l2']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def collector_update_allowed(name,previous):
    if name in {'tools/test_no_std.py','tests/unit/test_no_std_gate.py'}:
        return True
    # Schema migration: newly tracked checker files require checker reruns.
    return name not in previous and (
        name.startswith('tests/unit/')and name.endswith('.py')or
        name.startswith('tests/compiler/')and name.endswith('.mir'))


def qualified_vectors(spec,target):
    vectors=spec.get('target_vectors',spec['vectors'])
    return vectors*2 if target=='os9'and spec.get('os9_relocation')else vectors


def audit_smoke(folder,manifest,ids,profile,llvm_library=None):
    """Require exact case/opt/vector coverage and current source/binary evidence."""
    specs=json.loads(Path(manifest).read_text())
    llvm_library=Path(llvm_library or os.environ.get('COCO_LLVM_LIBRARY',ROOT/'build/llvm/lib/libLLVM.so.24.0git')).resolve()
    target='decb'if profile=='hdbdos'else'os9'
    specs={s['id']:s for s in specs if (not ids or s['id']in ids) and ('targets'not in s or target in s['targets'])}
    summaries=list(Path(folder).glob('*-summary.json'))
    if len(summaries)!=1:raise ValueError('missing/ambiguous summary: '+str(folder))
    rows=json.loads(summaries[0].read_text())
    expected={(name,opt)for name,spec in specs.items()
              for opt in spec.get('optimizations',{}).get(profile,
                       spec.get('optimizations',{}).get(target,['0','2']))}
    if len(rows)!=len(expected)or {(r['id'],r['optimization'])for r in rows}!=expected:
        raise ValueError('incomplete case coverage: '+str(folder))
    hashes={}
    def digest(p):
        p=Path(p)
        if p not in hashes:hashes[p]=sha(p)
        return hashes[p]
    records=[];sources={};vectors=0;panics=0
    for row in rows:
        spec=specs[row['id']]
        if row['status']!='PASS'or row['host']!='PASS':raise ValueError('unverified '+row['id'])
        if row['compiler_llvm_sha256']!=digest(llvm_library):raise ValueError('LLVM changed')
        source=Path(spec.get('source','tests/cases/'+row['id']+'.rs'))
        if not source.is_absolute():source=ROOT/source
        if row['source_sha256']!=digest(source):raise ValueError('case source changed')
        # Persisted per-case result location is independent of profile aliases.
        candidates=list(Path(folder).glob('*/'+row['id']+'/O'+row['optimization']+'/result.json'))
        if len(candidates)!=1:raise ValueError('missing per-case evidence '+row['id'])
        case_dir=candidates[0].parent
        if json.loads(candidates[0].read_text())!=row:raise ValueError('summary/per-case mismatch')
        if digest(case_dir/'case.rs')!=row['source_sha256']:raise ValueError('source snapshot differs')
        stored=json.loads((case_dir/'vectors.json').read_text())
        for key,value in spec.items():
            if stored.get(key)!=value:raise ValueError('case configuration changed: '+key)
        for name,value in row['dependency_sha256'].items():
            if digest(ROOT/name)!=value:raise ValueError('stale dependency '+name)
        if '#![no_std]'not in(case_dir/'target.rs').read_text()or 'libstd.rlib'in(case_dir/'link.log').read_text():raise ValueError('not a no_std binary')
        build_info=json.loads((case_dir/'build-info.json').read_text())
        library_prefix='build/sysroot/lib/rustlib/mc6809-unknown-'+target+'/lib/'
        for library in ['libcore.rlib','liballoc.rlib','libcompiler_builtins.rlib']:
            if build_info.get(library_prefix+library)!=digest(ROOT/library_prefix/library):
                raise ValueError('executed sysroot differs: '+library)
        for name,value in build_info.items():
            if name.startswith(library_prefix)and digest(ROOT/name)!=value:
                raise ValueError('native sysroot input changed: '+name)
        retained=check_case(case_dir,row['id'],row['optimization'])
        if row['id'].startswith(('combo_api_','core_api_','alloc_api_')):
            from no_std_api_checks import inspect_operations
            retained.update(inspect_operations(case_dir,row['id'],row['optimization']))
        ir=(case_dir/'regression.ll').read_text()
        if row['id']=='abi_os9_inlined_arena'and target=='os9'and row['optimization']=='2':
            if not re.search(r'alloca .*align 16',ir)or re.search(r'\bcall\b[^\n]*(?:allocate|deallocate)',ir):
                raise ValueError('arena alignment/inlining was lost')
            retained['actual_aligned_inlined_arena']=True
        if row['id'].startswith('differential_'):
            for helper in ['aligned_mix','packet_step']:
                if not re.search(r'call[^\n]*@[^\n]*'+helper+r'\(',ir):raise ValueError('generated helper eliminated: '+helper)
            if 'align 16'not in ir or 'store volatile i16'not in ir or 'load volatile ptr'not in ir:
                raise ValueError('generated runtime alignment/pointer barriers eliminated')
            if not re.search(r'call[^\n]*i16 %[^ (]+\(',ir):raise ValueError('generated indirect call eliminated')
            retained['aligned_pointer_join_aggregate_and_indirect_calls']=True
        if row['id'].startswith('combo_')and row['optimization']=='0'and spec.get('compact_lto'):
            body=re.search(r'define [^\n]*@[^ (]*8exercise\([^\n]* #(\d+)',ir)
            if not body or not re.search(r'^attributes #'+body[1]+r' = \{[^\n]*optnone',ir,re.M):
                raise ValueError('combined O0 exercise lost optnone')
            retained['combined_o0_body_optnone']=True
        binary=case_dir/('test.bin'if target=='decb'else'test.os9')
        if not binary.is_file():raise ValueError('missing executed binary')
        expected_vectors=qualified_vectors(spec,target)
        check_vectors(row['vectors'],expected_vectors)
        panics+=sum(v['status']=='PANIC_OR_TRAP'for v in row['vectors']);vectors+=len(row['vectors'])
        try:name=str(source.relative_to(ROOT))
        except ValueError:name=str(source)
        sources[name]=row['source_sha256']
        records.append(dict(id=row['id'],target=target,profile=profile,opt=row['optimization'],vectors=len(row['vectors']),binary_sha256=digest(binary),retained_operations=retained,evidence=str(case_dir)))
    return records,sources,vectors,panics


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--jobs',type=int,default=4)
    p.add_argument('--seed-count',type=int,default=8)
    p.add_argument('--alloc-seed-count',type=int,default=32)
    p.add_argument('--reuse-build',action='store_true',help='reuse installed sysroots; validate their current compiler/source fingerprints')
    p.add_argument('--resume',action='store_true',help='reuse successful stages only if campaign inputs match; all execution evidence is reaudited')
    p.add_argument('--audit-update',action='store_true',help='with --resume, permit only collector/checker input updates; recheck native evidence and rerun units/backend')
    a=p.parse_args()
    if a.jobs<1 or a.seed_count<1 or a.alloc_seed_count<1:p.error('positive jobs and seed-count required')
    if a.resume and not a.reuse_build:p.error('--resume requires --reuse-build')
    if a.audit_update and not a.resume:p.error('--audit-update requires --resume')
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=a.resume)
    py=sys.executable;stages=[];executions=[]
    env=dict(os.environ,RUSTC_BOOTSTRAP='1',RUSTC=str(ROOT/'.tools/bootstrap/bin/rustc'),RUSTDOC=str(ROOT/'.tools/bootstrap/bin/rustdoc'),RUSTFLAGS='-Zunstable-options',XROAR=str(ROOT/'.tools/xroar-input/bin/xroar'))
    # Scripts/manifests/runtime/compiler inputs are frozen throughout execution.
    inputs=[ROOT/'toolchain.lock.json',ROOT/'build/llvm/lib/libLLVM.so.24.0git']
    for tree,pattern in [('tools','*.py'),('tests','*.rs'),('tests','*.json'),('tests/unit','*.py'),('tests/compiler','*.ll'),('tests/compiler','*.mir'),('crates/coco-runtime/src','*.rs'),('runtime','*')]:
        inputs += [p for p in (ROOT/tree).rglob(pattern)if p.is_file() and '__pycache__'not in p.parts and not str(p.relative_to(ROOT)).startswith('tests/results/')]
    def fingerprints():return {str(p.relative_to(ROOT)):sha(p)for p in sorted(set(inputs))}
    signature=fingerprints();previous={};audit_update=None
    state=out/'summary.json'
    if a.resume:
        previous_state=json.loads(state.read_text())
        if previous_state['status']=='RUNNING':raise ValueError('campaign still running')
        changed={name for name in set(previous_state['input_sha256'])|set(signature)if previous_state['input_sha256'].get(name)!=signature.get(name)}
        if changed:
            if not a.audit_update or not all(collector_update_allowed(name,previous_state['input_sha256'])for name in changed):raise ValueError('campaign inputs changed; use a fresh output directory: '+str(sorted(changed)))
            audit_update={name:{'previous':previous_state['input_sha256'].get(name),'current':signature.get(name)}for name in sorted(changed)}
        previous={r['name']:r for r in previous_state['stages']}
        if a.audit_update:
            previous.pop('unit',None)
            previous.pop('backend',None)
        (out/('previous-summary-'+str(time.time_ns())+'.json')).write_text(state.read_text())
    def persist(status,**extra):state.write_text(json.dumps(dict(status=status,scope='HDB-DOS, NitrOS-9 I/II; no ROM/Level III',audit_update=audit_update,input_sha256=signature,stages=stages,**extra),indent=2)+'\n')
    def stage(name,cmd,timeout=3600):
        command=list(map(str,cmd));prior=previous.get(name)
        if prior and prior['status']=='PASS'and prior['command']==command:
            stages.append(dict(prior,reused=True));print(name,'REUSE (reaudited below)',flush=True);return
        logpath=out/(name+'.log')
        if logpath.exists():logpath.rename(out/(name+'-previous-'+str(time.time_ns())+'.log'))
        row=dict(name=name,status='RUNNING',command=command);stages.append(row);persist('RUNNING');start=time.monotonic()
        try:
            with logpath.open('w')as log:r=subprocess.run(command,cwd=ROOT,env=env,stdout=log,stderr=log,timeout=timeout)
            row.update(status='PASS'if r.returncode==0 else'FAIL',exit=r.returncode)
        except subprocess.TimeoutExpired:row.update(status='TIMEOUT')
        row['seconds']=time.monotonic()-start;persist('RUNNING');print(name,row['status'],flush=True)
        if row['status']!='PASS':raise RuntimeError(name+' failed; see '+str(logpath))
    try:
        if not a.reuse_build:
            for target in ['decb','os9']:
                stage('build-'+target,[py,'tools/build.py','--core-only','--target',target])
                stage('build-std-core-'+target,[py,'tools/build_std.py','--platform',target])
        # Input builds may install new archives, but must not mutate sources/LLVM.
        stage('unit',[py,'-m','unittest','discover','-s','tests/unit'])
        stage('host-alloc',[ROOT/'.tools/bootstrap/bin/cargo','test','--manifest-path','crates/coco-runtime/Cargo.toml','--features','alloc','--offline'])
        stage('host-atomics',[py,'tools/test_atomics_host.py','--output',out/'host-atomics'])
        stage('patch',[py,'tools/verify_backend_patch.py','--output',out/'patch.json'])
        stage('backend',[py,'tools/test_backend.py','--output',out/('backend-audit-update'if a.audit_update else'backend')])
        stage('compiler-fences',[py,'tools/test_compiler_fences.py','--output',out/'compiler-fences'])
        stage('critical-types',[py,'tools/test_critical_types.py','--output',out/'critical-types'])
        stage('input-emulator',[py,'tools/setup_input_devices.py','--jobs',a.jobs])
        for target in ['decb','os9']:
            lib=ROOT/f'build/sysroot/lib/rustlib/mc6809-unknown-{target}/lib'
            build=json.loads((lib/'core-build.json').read_text())
            if sha(lib/'libcore.rlib')!=build['artifact_sha256']:raise ValueError('stale core artifact')
            std_root=ROOT/('build/std'if target=='decb'else'build/std-os9')/'sysroot'
            if sha(std_root/f'lib/rustlib/mc6809-unknown-{target}/lib/libcore.rlib')!=build['artifact_sha256']:
                raise ValueError('std/no_std core artifacts differ')
            for name,value in build['source_sha256'].items():
                if sha(ROOT/name)!=value:raise ValueError('stale core input '+name)
        baseline=json.loads((ROOT/'tests/cases.json').read_text())
        base_ids=[c['id']for c in baseline if c['id'].startswith(('basic_','abi_','library_','memory_','rust_'))or c['id']in ['flow_branch','flow_loop','flow_match','flow_short_circuit','int_bitwise']]
        remaining_ids=[c['id']for c in baseline if c['id']not in base_ids]
        for profile in PROFILES:
            def smoke(name,manifest,ids=None):
                folder=out/(name+'-'+profile)
                cmd=[py,'tools/smoke.py','--manifest',manifest,'--target','decb'if profile=='hdbdos'else'os9','--results-dir',folder,'--jobs',a.jobs,'--overflow-checks','on']
                cmd+=['--storage','hdbdos']if profile=='hdbdos'else['--os9-profile',profile]
                for id in ids or []:cmd+=['--case',id]
                stage(name+'-'+profile,cmd)
                executions.append((folder,ROOT/manifest,ids,profile))
            smoke('base','tests/cases.json',base_ids)
            smoke('aligned','tests/os9_aligned_frames.json')
            smoke('core','tests/core_float.json',None if profile=='nitros9-l2'else['core_parse32','core_parse64'])
            smoke('services','tests/services.json')
            smoke('shared','tests/shared_services.json')
            smoke('combinations','tests/no_std_combinations.json')
            smoke('api-execution','tests/no_std_api_execution.json')
            smoke('alloc-stress','tests/alloc_stress.json')
            alloc_campaign=out/('alloc-generated-'+profile)
            stage('alloc-generated-'+profile,[py,'tools/differential_alloc.py','--output',alloc_campaign,'--profile',profile,'--seed-count',a.alloc_seed_count,'--grammar','5','--jobs',a.jobs])
            alloc_report=json.loads((alloc_campaign/'summary.json').read_text())
            if alloc_report['status']!='PASS'or alloc_report['seed_count']!=a.alloc_seed_count:raise ValueError('incomplete collection differential campaign')
            for seed in alloc_report['seeds']:
                path=Path(seed['folder']);executions.append((path/'results',path/'cases.json',None,profile))
            if profile=='hdbdos':
                smoke('atomics','tests/atomics.json')
                smoke('firmware','tests/firmware_cases.json',['runtime_critical','runtime_basic_firmware','runtime_firmware_irq','runtime_basic_inputs'])
                smoke('driver-combinations','tests/interrupt_stress.json',['runtime_irq_driver_interleave'])
            else:
                smoke('atomics','tests/os9_atomics.json')
                smoke('expected-panics','tests/os9_atomics_panic.json')
                smoke('devices','tests/os9_devices.json')
                smoke('input','tests/os9_input_cases.json')
            cmd=[py,'tools/differential.py','--grammar','3','--seed-count',a.seed_count,'--target','decb'if profile=='hdbdos'else'os9','--output',out/('differential-'+profile),'--jobs',a.jobs,'--minimize-on-failure']
            cmd+=['--storage','hdbdos']if profile=='hdbdos'else['--os9-profile',profile]
            stage('differential-'+profile,cmd)
            campaign=out/('differential-'+profile)
            report=json.loads((campaign/'campaign-summary.json').read_text())
            if report['status']!='PASS'or report['seed_count']!=a.seed_count or report['unique_source_bodies']!=a.seed_count:raise ValueError('incomplete differential campaign')
            for seed in report['seeds']:
                folder=Path(seed['folder']);executions.append((folder/'results',folder/'cases.json',None,profile))
            # Complete the original main smoke without rebuilding the base
            # cases already executed above; keep panic expectations separate.
            smoke('remaining','tests/cases.json',remaining_ids)
            smoke('panics','tests/panic.json')
        stage('mutation-api',[py,'tools/mutate_no_std_api.py','--output',out/'mutation-api'])
        stage('mutation-combinations',[py,'tools/mutate_no_std_combinations.py','--output',out/'mutation-combinations'])
        stage('mutation-atomic-restore',[py,'tools/mutate_atomics.py','--output',out/'mutation-atomic-restore'])
        for profile in ['nitros9-l1','nitros9-l2']:stage('mutation-signals-'+profile,[py,'tools/mutate_os9_atomics.py','--profile',profile,'--output',out/('mutation-signals-'+profile)])
        records=[];sources={};vectors=0;panics=0
        for folder,manifest,ids,profile in executions:
            rs,ss,vs,ps=audit_smoke(folder,manifest,ids,profile);records+=rs;sources.update(ss);vectors+=vs;panics+=ps
        evidence=dict(status='PASS',llvm_sha256=sha(ROOT/'build/llvm/lib/libLLVM.so.24.0git'),cases=records,source_sha256=sources)
        (out/'execution-evidence.json').write_text(json.dumps(evidence,indent=2)+'\n')
        alloc_evidence=dict(evidence,cases=[r for r in records if r['id'].startswith('alloc_')])
        (out/'alloc-execution-evidence.json').write_text(json.dumps(alloc_evidence,indent=2)+'\n')
        stage('alloc-stack-profiler',[py,'tools/setup_stack_profiler.py','--jobs',a.jobs])
        stage('alloc-resources',[py,'tools/profile_alloc_stress.py','--evidence',out/'alloc-execution-evidence.json','--output',out/'alloc-resources','--limits','tests/alloc_resource_limits_v5.json','--jobs',a.jobs])
        stage('alloc-negative-oom',[py,'tools/mutate_alloc_stress.py','--output',out/'alloc-negative-oom'])
        stage('api-inventory',[py,'tools/core_alloc_inventory.py','--output',out/'api-inventory','--evidence',out/'execution-evidence.json'])
        if fingerprints()!=signature:raise ValueError('campaign source/LLVM changed')
        persist('PASS',configurations=len(records),verified_target_executions=vectors,verified_expected_panics=panics,unique_case_ids=len({r['id']for r in records}),records=records,core_artifacts={t:sha(ROOT/f'build/sysroot/lib/rustlib/mc6809-unknown-{t}/lib/libcore.rlib')for t in ['decb','os9']},resource_limits=['Floating formatting qualified only on Level II; DECB/Level I parsing only','Not the entire compiler/std or binary128 arithmetic matrix','No physical hardware validation'])
        print('PASS:',len(records),'configurations /',vectors,'verified target executions',flush=True)
        return 0
    except Exception:
        persist('FAIL',detail=traceback.format_exc());print(traceback.format_exc(),flush=True);return 1

if __name__=='__main__':raise SystemExit(main())
