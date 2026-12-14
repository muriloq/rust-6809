#!/usr/bin/env python3
"""Run and audit the complete std increment without physical hardware.

Each subprocess owns its evidence directory. Failures and diagnostics are retained;
independent stages continue, but dependent stages never run after a failed gate.
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--std-only', action='store_true', help='qualify std; run kernel/ROM campaigns separately')
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists():
        parser.error('choose a fresh evidence directory')
    out.mkdir(parents=True)
    report = dict(status='RUNNING', physical_execution='NOT_RUN', std_only=args.std_only, stages=[])
    report['driver_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    py = sys.executable
    jobs = str(args.jobs)

    def stage(name, command, dependencies=()):
        previous = {s['name']: s['status'] for s in report['stages']}
        row = dict(name=name, command=list(map(str, command)),
                   started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        if any(previous.get(n) != 'PASS' for n in dependencies):
            row.update(status='BLOCKED', dependencies=list(dependencies))
        else:
            log = out / (name + '.log')
            print(name, 'RUNNING', flush=True)
            start = time.monotonic()
            try:
                with log.open('w') as stream:
                    result = subprocess.run(row['command'], cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, timeout=7200)
                row.update(status='PASS' if result.returncode == 0 else 'FAIL',returncode=result.returncode)
            except subprocess.TimeoutExpired:
                row.update(status='TIMEOUT')
            row.update(wall_seconds=time.monotonic()-start,log=str(log))
        report['stages'].append(row)
        (out / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
        print(name, row['status'], flush=True)

    stage('unit', [py, '-m', 'unittest', 'discover', '-s', 'tests/unit'])
    stage('backend', [py, 'tools/test_backend.py', '--output', out / 'backend'])
    stage('build-decb', [py, 'tools/build_std.py', '--platform', 'decb'])
    stage('build-os9', [py, 'tools/build_std.py', '--platform', 'os9'])
    stage('std-os9-l1-small', [py, 'tools/test_std_os9.py', '--manifest', 'tests/std/os9_l1.json', '--profile', 'nitros9-l1', '--output', out / 'std-os9-l1-small', '--jobs', jobs], ['build-os9'])
    stage('audit-os9-l1-small', [py, 'tools/report_l1_std.py', out / 'std-os9-l1-small', '--output', out / 'std-os9-l1-small-report.json'], ['std-os9-l1-small'])
    stage('l1-f64-mutation', [py, 'tools/mutate_l1_f64.py', '--output', out / 'l1-f64-mutation'], ['build-os9'])
    stage('std-os9', [py, 'tools/test_std_os9.py', '--output', out / 'std-os9', '--profile',
                     'nitros9-l2', 'tandy-l2', 'tandy-l2-beta', 'tandy-windowing', '--opt', '0', '2', '--jobs', jobs], ['build-os9'])
    stage('audit-os9', [py, 'tools/report_std_os9.py', out / 'std-os9', '--output', out / 'std-os9-report.json'], ['std-os9'])
    for storage in ['decb', 'hdbdos']:
        name = 'std-' + storage
        stage(name, [py, 'tools/test_std.py', '--output', out / name, '--storage', storage,
                     '--opt', '0', '2', '--jobs', jobs], ['build-decb'])
        stage('audit-' + storage, [py, 'tools/report_std.py', out / name, '--output', out / (name + '-report.json')], [name])
    if args.std_only:
        report['status'] = 'PASS' if all(s['status'] == 'PASS' for s in report['stages']) else 'FAIL'
        (out / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
        print(report['status'], flush=True)
        return 0 if report['status'] == 'PASS' else 1
    stage('div10-mutation', [py, 'tools/mutate_div10.py', '--output', out / 'div10-mutation'], ['build-os9'])
    stage('stack-profiler-build', [py, 'tools/setup_stack_profiler.py'])
    stage('std-memory', [py, 'tools/profile_std_memory.py', '--output', out / 'std-memory'], ['stack-profiler-build','build-decb','build-os9'])
    stage('audit-std-memory', [py, 'tools/report_std_memory.py', out / 'std-memory', '--output', out / 'std-memory-report.json'], ['std-memory'])
    stage('benchmark-host', [py, 'tools/benchmark_host.py', '--output', out / 'benchmark-host'])
    stage('benchmark-kernels', [py, 'tools/benchmark.py', '--repeat', '3', '--jobs', jobs,
                                '--output', out / 'benchmark-kernels'], ['backend', 'benchmark-host'])
    stage('audit-kernels', [py, 'tools/report_benchmarks.py', out / 'benchmark-kernels'], ['benchmark-kernels'])
    stage('rom-smoke', [py, 'tools/smoke.py', '--target', 'rom', '--reuse-rom', '--parallel-machines',
                        '--jobs', jobs, '--results-dir', out / 'rom-smoke'], ['backend'])
    stage('rom-panic', [py, 'tools/smoke.py', '--target', 'rom', '--panic', '--reuse-rom',
                        '--parallel-machines', '--jobs', jobs, '--results-dir', out / 'rom-panic'], ['backend'])
    stage('audit-rom', [py, 'tools/report_results.py', '--target', 'rom', '--results-dir', out / 'rom-smoke',
                        '--output', out / 'rom-report.json'], ['rom-smoke'])
    stage('audit-rom-panic', [py, 'tools/report_results.py', '--target', 'rom', '--suite', 'panic',
                             '--results-dir', out / 'rom-panic', '--output', out / 'rom-extra-panic-report.json'], ['rom-panic'])
    stage('profile-parser', [py, 'tools/profile_os9_parser.py', '--output', out / 'parser-profile',
                            '--sysroot', out / 'std-os9/sysroot', '--repeat', '3'], ['audit-os9'])
    stage('audit-parser', [py, 'tools/report_os9_parser.py', out / 'parser-profile',
                          '--output', out / 'parser-report.json'], ['profile-parser'])
    report['status'] = 'PASS' if all(s['status'] == 'PASS' for s in report['stages']) else 'FAIL'
    (out / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
    print(report['status'], flush=True)
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
