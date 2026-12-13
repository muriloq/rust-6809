#!/usr/bin/env python3
"""Audit complete, current-source smoke evidence; refuse partial/stale passes."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

from stress_checks import check_case

ROOT = Path(__file__).resolve().parents[1]


def sections(path):
    found = {}
    for line in path.read_text().splitlines():
        fields = line.split()
        if len(fields) == 5 and fields[4].startswith('.'):
            found[fields[4]] = int(fields[2], 16)
    return found


def select_evidence(record, folder, case, source_hash, overlays, target):
    """Replace stale evidence only; a current failure must remain visible."""
    replacements=[]
    identity=(record['id'],record['optimization'])
    for overlay in overlays:
        metadata=folder/'vectors.json'
        old_case=json.loads(metadata.read_text()) if metadata.exists() else None
        reasons=[]
        if record.get('source_sha256')!=source_hash:reasons.append('stale source')
        if old_case!=case:reasons.append('stale case configuration')
        if not reasons:break
        candidate=overlay/target/record['id']/('O'+record['optimization'])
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


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--results-dir', type=Path, default=ROOT / 'build/results')
    parser.add_argument('--overlay', type=Path, action='append', default=[], help='explicit roots containing current-source reruns to replace stale-source evidence; every selected record undergoes all checks')
    args = parser.parse_args()
    cases = json.loads((ROOT / 'tests/cases.json').read_text()) + json.loads((ROOT / 'tests/panic.json').read_text())
    profiles = json.loads((ROOT / 'tests/os9_profiles.json').read_text())
    targets = ['decb', 'rom'] + [p['result_id'] for p in profiles.values() if p['available']]
    failures, totals, kernels, overrides = [], [], [], []
    llvm = ROOT / "build/llvm/lib/libLLVM.so.24.0git"
    llvm_hash = hashlib.sha256(llvm.read_bytes()).hexdigest() if llvm.exists() else None
    for target in targets:
        expected_ids = {(c['id'], level) for c in cases for level in ['0', '2']}
        path = args.results_dir / (target + '-summary.json')
        if not path.exists():
            failures.append(f'{target}: missing summary')
            continue
        records = json.loads(path.read_text())
        ids = {(r['id'], r['optimization']) for r in records}
        if ids != expected_ids or len(records) != len(expected_ids):
            failures.append(f'{target}: missing/duplicate/unexpected configurations: {sorted(expected_ids - ids)}')
        by_id = {c['id']: c for c in cases}
        vectors,panics = 0,0
        for r in records:
            folder = args.results_dir / target / r["id"] / ("O" + r["optimization"])
            current_case = by_id.get(r['id'])
            if not current_case:
                continue
            current_source = ROOT / current_case.get('source', 'tests/cases/' + r['id'] + '.rs')
            current_hash = hashlib.sha256(current_source.read_bytes()).hexdigest()
            r,folder,replacements=select_evidence(r,folder,current_case,current_hash,args.overlay,target)
            overrides.extend(replacements)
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
    summary = dict(status='PASS' if not failures else 'INCOMPLETE_OR_FAILED', llvm_sha256=llvm_hash, targets=totals,
                   total_configurations=sum(t['configurations'] for t in totals),
                   total_verified_vectors=sum(t['verified_vectors'] for t in totals),
                   total_verified_rust_panics=sum(t['verified_rust_panics'] for t in totals),
                   kernels=kernels, evidence_root=str(args.results_dir), targeted_reruns=overrides, failures=failures)
    args.results_dir.mkdir(parents=True, exist_ok=True)
    (args.results_dir / 'verified-summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
