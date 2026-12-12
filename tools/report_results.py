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
        vectors = 0
        for r in records:
            folder = args.results_dir / target / r["id"] / ("O" + r["optimization"])
            original_id = (r["id"], r["optimization"])
            current_case = by_id.get(r['id'])
            if not current_case:
                continue
            current_source = ROOT / current_case.get('source', 'tests/cases/' + r['id'] + '.rs')
            current_hash = hashlib.sha256(current_source.read_bytes()).hexdigest()
            for overlay in args.overlay:
                # A passing rerun must never hide a failure of the same current
                # source in the base run. This option only replaces stale code.
                if r.get('source_sha256') == current_hash:
                    break
                candidate = overlay / target / r["id"] / ("O" + r["optimization"])
                if (candidate / "result.json").exists():
                    r = json.loads((candidate / "result.json").read_text())
                    assert (r["id"], r["optimization"]) == original_id, "overlay identity mismatch"
                    folder = candidate
                    overrides.append(dict(target=target, id=r["id"], optimization=r["optimization"], evidence=str(folder)))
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
            if target in ['decb', 'rom']:
                for v in actual:
                    if v['status'] == 'PASS' and not v.get('result_canaries'):
                        failures.append(label + ': result canaries not checked')
                        break
            if 'stress' in case.get('groups', []):
                try:
                    check_case(folder, case['id'], r['optimization'])
                except (AssertionError, OSError, ValueError) as error:
                    failures.append(label + ': retained-operation coverage failed: ' + str(error))
            vectors += sum(bool(v.get('verified')) for v in actual)
            if target == 'rom' and r['id'].startswith('kernel_'):
                size = sections(folder / 'program.map')
                kernels.append(dict(id=r['id'], optimization=r['optimization'], target=target,
                    linked_code_and_rodata_bytes=size.get('.text', 0),
                    initialized_ram_bytes=size.get('.data', 0), zeroed_ram_bytes=size.get('.bss', 0),
                    direct_page_reserve_bytes=size.get('.dp', 0),
                    padded_rom_bytes=(folder / 'test.rom').stat().st_size,
                    cpu_cycles=None, measured_peak_stack=None))
        totals.append(dict(target=target, configurations=len(records), verified_vectors=vectors))
    summary = dict(status='PASS' if not failures else 'INCOMPLETE_OR_FAILED', llvm_sha256=llvm_hash, targets=totals,
                   total_configurations=sum(t['configurations'] for t in totals),
                   total_verified_vectors=sum(t['verified_vectors'] for t in totals),
                   kernels=kernels, evidence_root=str(args.results_dir), targeted_reruns=overrides, failures=failures)
    args.results_dir.mkdir(parents=True, exist_ok=True)
    (args.results_dir / 'verified-summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
