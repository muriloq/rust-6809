#!/usr/bin/env python3
"""Audit parser clock samples and export all per-vector measurements."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import statistics

from os9 import validate_locations
from profile_os9_parser import instrument, intervals
from test_std_os9 import validate

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run = args.run.resolve()
    summary = json.loads((run / 'summary.json').read_text())
    assert summary['status'] == 'PASS'
    source = ROOT / 'tests/std/float_parse_boundaries64.rs'
    assert hashlib.sha256(source.read_bytes()).hexdigest() == summary['source_sha256']
    diagnostic, literals = instrument(source.read_text())
    assert (run / 'probe.rs').read_text() == diagnostic
    assert literals == summary['vectors']
    assert summary['quantization_seconds'] == 1
    keys = {(r['profile'], r['opt']) for r in summary['results']}
    assert keys == {(p, o) for p in ['nitros9-l2', 'tandy-l2'] for o in ['0', '2']}
    assert len(summary['results']) == len(keys)
    rows, totals, evidence = [], [], []
    for config in summary['results']:
        folder = run / config['profile'] / ('O' + config['opt'])
        assert config['status'] == 'PASS' and len(config['results']) == summary['repeated']
        assert hashlib.sha256((folder / 'test.os9').read_bytes()).hexdigest() == config['artifact_sha256']
        measurements = []
        for index, result in enumerate(config['results'], 1):
            work = folder / ('vector-%03d' % index)
            assert json.loads((work / 'result.json').read_text()) == result
            assert result['verified'] and result['status'] == 'PASS' and result['child_exit'] == 0
            files = {n: (work / n).read_bytes() for n in ['output', 'errors', 'status', 'done', 'locations', 'profile']}
            assert validate(files, dict(expected_exit=0, target_output_contains=['PASS:float_parse_boundaries64']))['verified']
            validate_locations(files['locations'], 2)
            samples = intervals(files['profile'], len(literals))
            assert samples == result['measurements']
            measurements.append(samples)
            evidence.append(dict(path=str(work), files_sha256={n: hashlib.sha256(b).hexdigest() for n, b in files.items()}))
        for index, literal in enumerate(literals):
            times = [sample[index]['elapsed_guest_seconds'] for sample in measurements]
            rows.append(dict(profile=config['profile'], opt=config['opt'], vector=index,
                             decimal=literal, length=len(literal), median_guest_seconds=statistics.median(times),
                             min_guest_seconds=min(times), max_guest_seconds=max(times), repetitions=len(times)))
        totals.append(dict(profile=config['profile'], opt=config['opt'],
                           summed_conversion_guest_seconds=[sum(m['elapsed_guest_seconds'] for m in sample)
                                                            for sample in measurements]))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    csv_path = args.output.with_suffix('.csv')
    with csv_path.open('w') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    report = dict(status='PASS', kind='elapsed OS-9 guest-clock profiling; not calibrated CPU cycles',
                  quantization_seconds=1, source_sha256=summary['source_sha256'],
                  auditor_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  configurations=len(summary['results']), verified_executions=len(evidence),
                  vectors_per_execution=len(literals), csv_sha256=hashlib.sha256(csv_path.read_bytes()).hexdigest(),
                  evidence_root=str(run), totals=totals, rows=rows, evidence=evidence)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print('PASS:', len(evidence), 'executions;', len(rows), 'per-vector/profile/optimization rows')


if __name__ == '__main__':
    main()
