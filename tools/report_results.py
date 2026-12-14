#!/usr/bin/env python3
"""Audit complete, current-source smoke evidence; refuse partial/stale passes."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

from stress_checks import check_case

ROOT = Path(__file__).resolve().parents[1]


def stale_dependencies(record):
    return [name for name, digest in record.get('dependency_sha256', {}).items()
            if not (ROOT / name).is_file() or hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest]


def sections(path):
    found = {}
    for line in path.read_text().splitlines():
        fields = line.split()
        if len(fields) == 5 and fields[4].startswith('.'):
            found[fields[4]] = int(fields[2], 16)
    return found


def select_evidence(record, folder, case, source_hash, overlays, target):
    """Select stale evidence or refresh a pass; current failures remain visible."""
    replacements=[]
    identity=(record['id'],record['optimization'])
    for overlay in overlays:
        metadata=folder/'vectors.json'
        old_case=json.loads(metadata.read_text()) if metadata.exists() else None
        reasons=[]
        if record.get('source_sha256')!=source_hash:reasons.append('stale source')
        if old_case!=case:reasons.append('stale case configuration')
        reasons += ['stale dependency: '+name for name in stale_dependencies(record)]
        candidate=overlay/target/record['id']/('O'+record['optimization'])
        if not reasons:
            if record.get('status') != 'PASS' or not (candidate/'result.json').exists():break
            reasons=['explicit refresh of previous PASS']
        if not (candidate/'result.json').exists():continue
        selected=json.loads((candidate/'result.json').read_text())
        assert (selected['id'],selected['optimization'])==identity, 'overlay identity mismatch'
        replacements.append(dict(target=target,id=record['id'],optimization=record['optimization'],
            previous_status=record['status'],reasons=reasons,
            previous_native_codegen=old_case.get('native_codegen') if old_case else None,
            selected_native_codegen=case.get('native_codegen'),evidence=str(candidate)))
        record,folder=selected,candidate
    return record,folder,replacements


def check_vectors(actual, expected):
    if len(actual)!=len(expected):raise ValueError('vector count differs')
    for index,(value,vector) in enumerate(zip(actual,expected),1):
        if value.get('input')!=vector['input'] or value.get('expected')!=vector['expected']:
            raise ValueError(f'vector {index}: input/expected literal differs')
        status=vector.get('expected_status','PASS')
        if not value.get('verified') or value.get('status')!=status:
            raise ValueError(f'vector {index}: outcome was not verified')
        if status=='PASS' and value.get('actual')!=vector['expected']:
            raise ValueError(f'vector {index}: actual output differs')
        if status=='PANIC_OR_TRAP' and not value.get('panic_handler_reached'):
            raise ValueError(f'vector {index}: Rust panic handler not observed')


def select_runner_retry(record, folder, roots, target):
    """Only explicit infrastructure retries of identical binaries may replace a run."""
    allowed = {'TIMEOUT', 'RUNNER_ERROR'}
    if record.get('status') not in allowed:
        return record, folder, []
    assert all(v.get('verified') or v.get('status') in allowed for v in record.get('vectors', [])), 'retry contains a semantic failure'
    for root in roots:
        candidate = root / target / record['id'] / ('O' + record['optimization'])
        if not (candidate / 'result.json').exists():
            continue
        selected = json.loads((candidate / 'result.json').read_text())
        proof = selected['infrastructure_retry']
        original_hash = hashlib.sha256((folder / 'result.json').read_bytes()).hexdigest()
        assert proof['original_result_sha256'] == original_hash, 'retry original differs'
        for key in ['id', 'target', 'optimization', 'source_sha256', 'compiler_llvm_sha256', 'dependency_sha256', 'overflow_checks', 'host', 'os9_profile']:
            assert selected.get(key) == record.get(key), 'retry changed ' + key
        assert (candidate / 'vectors.json').read_bytes() == (folder / 'vectors.json').read_bytes(), 'retry changed vectors'
        allowed_binaries = {'test.bin', 'test.dsk'} if target == 'decb' else {'test.os9', 'runner.os9', 'runner-padded.os9', 'padding.os9', 'finish.os9'}
        expected_binaries = allowed_binaries if target == 'decb' else {p.name for p in folder.glob('*.os9')}
        assert set(proof['binary_sha256']) == expected_binaries, 'incomplete retry binary fingerprints'
        for name, digest in proof['binary_sha256'].items():
            assert name in allowed_binaries, 'unexpected retry binary'
            assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest
            assert hashlib.sha256((candidate / name).read_bytes()).hexdigest() == digest
        if target != 'decb':
            assert 'test.os9' in proof['binary_sha256'] and 'runner.os9' in proof['binary_sha256'], 'missing retry binaries'
        bind_logs=proof.get('bind_failure_logs',{})
        for i,value in enumerate(record.get('vectors',[])):
            if not value.get('verified') and value.get('status')=='RUNNER_ERROR':
                assert target=='decb' and str(i) in bind_logs, 'unproven runner failure cannot be replaced'
                log=folder/f'vector-{i+1:03}.xroar.log'
                assert hashlib.sha256(log.read_bytes()).hexdigest()==bind_logs[str(i)]
                assert '[gdb] WARNING: bind 127.0.0.1:' in log.read_text() and ' failed' in log.read_text(), 'missing bind failure evidence'
        assert selected['status'] == 'PASS', 'retry did not pass'
        indices=proof['replayed_original_vector_indices']
        assert len(indices)==len(set(indices)), 'duplicate retry vector'
        assert set(indices) <= set(range(len(selected['vectors']))), 'invalid retry vector index'
        for i,value in enumerate(selected['vectors']):
            if i not in indices:
                assert value == record['vectors'][i] and value.get('verified'), 'retry altered unreplayed vector'
        for sequence,i in enumerate(indices,1):
            evidence = candidate / (f'vector-{sequence:03}.json' if target=='decb' else f'vector-{sequence:03}/result.json')
            assert json.loads(evidence.read_text()) == selected['vectors'][i], 'retry vector evidence differs'
        return selected, candidate, [dict(target=target, id=record['id'], optimization=record['optimization'],
            previous_status=record['status'], original_evidence=str(folder), original_result_sha256=original_hash,
            replayed_vectors=len(indices),
            reasons=['explicit infrastructure retry with identical binaries and unchanged timeout limits'], evidence=str(candidate))]
    return record, folder, []


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--results-dir', type=Path, default=ROOT / 'build/results')
    parser.add_argument('--overlay', type=Path, action='append', default=[], help='explicit reruns for stale sources/dependencies/configurations or previous passes; every selected record is audited')
    parser.add_argument('--runner-retry', type=Path, action='append', default=[], help='explicit identical-binary timeout or proven debugger-bind retries; semantic failures cannot be replaced')
    parser.add_argument('--target', action='append', help='audit only explicitly selected targets; default still requires every available target')
    parser.add_argument('--panic-results-dir', type=Path, help='separate intentional-panic smoke evidence to audit alongside normal cases')
    parser.add_argument('--output', type=Path, help='audit JSON destination')
    parser.add_argument('--suite', choices=['all','panic'], default='all', help='explicit expected case matrix; default includes normal and panic cases')
    args = parser.parse_args()
    panic_cases=json.loads((ROOT / 'tests/panic.json').read_text())
    panic_ids={case['id'] for case in panic_cases}
    cases = json.loads((ROOT / 'tests/cases.json').read_text()) + panic_cases
    if args.suite=='panic':cases=panic_cases
    profiles = json.loads((ROOT / 'tests/os9_profiles.json').read_text())
    targets = ['decb', 'rom'] + [p['result_id'] for p in profiles.values() if p['available']]
    if args.target:
        if set(args.target)-set(targets):parser.error('unknown/unavailable audit target')
        targets=list(dict.fromkeys(args.target))
    failures, totals, kernels, overrides = [], [], [], []
    llvm = ROOT / "build/llvm/lib/libLLVM.so.24.0git"
    llvm_hash = hashlib.sha256(llvm.read_bytes()).hexdigest() if llvm.exists() else None
    for target in targets:
        expected_ids = {(c['id'], level) for c in cases for level in ['0', '2']}
        path = args.results_dir / (target + ('-panic' if args.suite=='panic' else '') + '-summary.json')
        if not path.exists():
            failures.append(f'{target}: missing summary')
            continue
        records = json.loads(path.read_text())
        if args.panic_results_dir:
            panic_path=args.panic_results_dir/(target+'-panic-summary.json')
            if not panic_path.exists():
                failures.append(f'{target}: missing panic summary')
            else:records+=json.loads(panic_path.read_text())
        ids = {(r['id'], r['optimization']) for r in records}
        if ids != expected_ids or len(records) != len(expected_ids):
            failures.append(f'{target}: missing/duplicate/unexpected configurations: {sorted(expected_ids - ids)}')
        by_id = {c['id']: c for c in cases}
        vectors,panics = 0,0
        for r in records:
            folder = args.results_dir / target / r["id"] / ("O" + r["optimization"])
            if args.panic_results_dir and r['id'] in panic_ids:
                folder=args.panic_results_dir/target/r['id']/('O'+r['optimization'])
            current_case = by_id.get(r['id'])
            if not current_case:
                continue
            current_source = ROOT / current_case.get('source', 'tests/cases/' + r['id'] + '.rs')
            current_hash = hashlib.sha256(current_source.read_bytes()).hexdigest()
            r,folder,replacements=select_evidence(r,folder,current_case,current_hash,args.overlay,target)
            overrides.extend(replacements)
            r,folder,retries=select_runner_retry(r,folder,args.runner_retry,target)
            overrides.extend(retries)
            label = f"{target}/{r['id']}/O{r['optimization']}"
            case = by_id.get(r['id'])
            if not case:
                continue
            source = ROOT / case.get('source', 'tests/cases/' + case['id'] + '.rs')
            if r.get('source_sha256') != hashlib.sha256(source.read_bytes()).hexdigest():
                failures.append(label + ': stale source')
            if r.get("compiler_llvm_sha256") != llvm_hash:
                failures.append(label + ": stale/different LLVM library")
            if r.get('overflow_checks') != 'on':
                failures.append(label + ': wrong overflow-check configuration')
            failures += [label + ': stale dependency: ' + name for name in stale_dependencies(r)]
            if json.loads((folder / 'vectors.json').read_text()) != case:
                failures.append(label + ': stale vector metadata')
            count = len(case.get('target_vectors', case['vectors']))
            if target not in ['decb', 'rom'] and case.get('os9_relocation'):
                count *= 2
            actual = r.get('vectors', [])
            if r.get('host') != 'PASS' or r['status'] != 'PASS' or len(actual) != count or not all(v.get('verified') for v in actual):
                failures.append(label + ': not a complete verified pass')
            expected=case.get('target_vectors',case['vectors'])
            if target not in ['decb','rom'] and case.get('os9_relocation'):expected=expected*2
            try:check_vectors(actual,expected)
            except ValueError as error:failures.append(label+': '+str(error))
            if target in ['decb', 'rom']:
                for v in actual:
                    if v['status'] == 'PASS' and not v.get('result_canaries'):
                        failures.append(label + ': result canaries not checked')
                        break
            if target == 'decb':
                # Unlike loaded bytes, NOLOAD BSS is absent from the envelope.
                end=next((int(line.split()[0],16) for line in (folder / 'program.map').read_text().splitlines()
                          if line.rstrip().endswith('__bss_end = .')), None)
                if end is None or end > 0x8000:
                    failures.append(label + ': BSS exceeds writable DECB RAM')
            if set(case.get('groups', [])) & {'stress', 'combinations'}:
                try:
                    check_case(folder, case['id'], r['optimization'])
                except (AssertionError, OSError, ValueError) as error:
                    failures.append(label + ': retained-operation coverage failed: ' + str(error))
            vectors += sum(bool(v.get('verified')) for v in actual)
            panics += sum(v.get('status')=='PANIC_OR_TRAP' and bool(v.get('verified')) and bool(v.get('panic_handler_reached')) for v in actual)
            if target == 'rom' and r['id'].startswith('kernel_'):
                size = sections(folder / 'program.map')
                kernels.append(dict(id=r['id'], optimization=r['optimization'], target=target,
                    linked_code_and_rodata_bytes=size.get('.text', 0),
                    initialized_ram_bytes=size.get('.data', 0), zeroed_ram_bytes=size.get('.bss', 0),
                    direct_page_reserve_bytes=size.get('.dp', 0),
                    padded_rom_bytes=(folder / 'test.rom').stat().st_size,
                    cpu_cycles=None, measured_peak_stack=None))
        totals.append(dict(target=target, configurations=len(records), verified_vectors=vectors,verified_rust_panics=panics))
    summary = dict(status='PASS' if not failures else 'INCOMPLETE_OR_FAILED', suite=args.suite, llvm_sha256=llvm_hash, targets=totals,
                   total_configurations=sum(t['configurations'] for t in totals),
                   total_verified_vectors=sum(t['verified_vectors'] for t in totals),
                   total_verified_rust_panics=sum(t['verified_rust_panics'] for t in totals),
                   kernels=kernels, evidence_root=str(args.results_dir), targeted_reruns=overrides, failures=failures)
    args.results_dir.mkdir(parents=True, exist_ok=True)
    destination=args.output or args.results_dir/'verified-summary.json'
    destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
