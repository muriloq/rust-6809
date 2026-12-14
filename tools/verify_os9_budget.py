#!/usr/bin/env python3
"""Replay an identical std executable at two deadlines, preserving its oracle."""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import shutil
from os9 import execute_os9
from test_std_os9 import validate

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--case-run', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--low', type=int, default=240)
    parser.add_argument('--high', type=int, required=True)
    args = parser.parse_args()
    base = args.case_run.resolve()
    original = json.loads((base / 'result.json').read_text())
    spec = next(c for c in json.loads((ROOT / 'tests/std/os9.json').read_text()) if c['id'] == original['id'])
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    assert sha(ROOT / spec['source']) == original['source_sha256']
    assert sha(base / 'test.os9') == original['artifact_sha256']
    if args.output.exists() or not 0 < args.low < args.high:
        parser.error('choose a fresh output and increasing positive budgets')
    args.output.mkdir(parents=True)

    def replay(seconds):
        folder = args.output / str(seconds)
        folder.mkdir()
        for name in ['test.os9', 'runner.os9', 'finish.os9']:
            shutil.copyfile(base / name, folder / name)
        vector = dict(spec['vectors'][0], simulated_seconds=seconds, startup_prefix='chd /dd\r', reserve_std_space=True,
                      collect_files=['errors', *spec['vectors'][0].get('expected_files', {})])
        modules = [ROOT / '.sources/mc6809/lib/clang/24/lib/mc6809-unknown-os9/FPO9'] if vector.get('fpo9', True) else []
        result = execute_os9(folder, [vector], profile=original['profile'], validator=validate, additional_modules=modules)[0]
        return dict(seconds=seconds, artifact_sha256=sha(folder / 'test.os9'), **result)

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(replay, [args.low, args.high]))
    passed = (results[0]['status'] == 'TIMEOUT' and not results[0]['verified'] and results[1].get('verified')
              and results[0]['artifact_sha256'] == results[1]['artifact_sha256'])
    report = dict(status='PASS' if passed else 'FAIL', case=original['id'], profile=original['profile'], opt=original['opt'],
                  source_sha256=original['source_sha256'], vector=spec['vectors'][0],
                  scope='identical executable and full std media recipe; only simulated-time budget changes',
                  evidence_root=str(args.output.resolve()), binary_source=str(base), results=results)
    (args.output / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
    print(report['case'], report['status'], [(r['seconds'], r['status']) for r in results])
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
