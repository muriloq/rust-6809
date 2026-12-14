#!/usr/bin/env python3
"""Audit qualified campaigns, then export reports, benchmark data and charts.

No physical hardware is accessed and no result is inferred from a successful
build. Every publication gate reopens the actual executable/output evidence.
"""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--std-run', type=Path, required=True)
    parser.add_argument('--os9-run', type=Path, help='explicit complete OS-9 requalification after budget-only changes')
    parser.add_argument('--bench-run', type=Path, required=True)
    parser.add_argument('--parser-run', type=Path, required=True)
    parser.add_argument('--rom-run', type=Path, required=True)
    parser.add_argument('--panic-run', type=Path, required=True)
    parser.add_argument('--date', required=True)
    parser.add_argument('--unit-log', type=Path, help='final unit run if newer than the campaign initial unit stage')
    args = parser.parse_args()
    py = sys.executable
    work = args.std_run.resolve() / 'exports'
    work.mkdir(exist_ok=True)

    def command(argv):
        subprocess.run(list(map(str, argv)), cwd=ROOT, check=True)

    reports = {}
    unit_log=args.unit_log or args.std_run/'unit.log'
    match=re.search(r'Ran (\d+) tests[^\n]*\n\nOK\s*$',unit_log.read_text())
    assert match,'final unit suite did not pass'
    backend_log=args.std_run/'backend.log'
    assert backend_log.read_text().strip().splitlines()[-1].startswith('PASS backend'),'backend checks did not pass'
    compiler_checks=dict(status='PASS',unit_tests=int(match[1]),unit_log=str(unit_log.resolve()),
                         unit_log_sha256=hashlib.sha256(unit_log.read_bytes()).hexdigest(),
                         unit_sources_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                                              for p in sorted((ROOT/'tests/unit').glob('test_*.py'))},
                         backend_log=str(backend_log.resolve()),backend_log_sha256=hashlib.sha256(backend_log.read_bytes()).hexdigest())
    prior_os9 = None
    if args.os9_run:
        old = args.std_run / 'std-os9'
        original = json.loads((old / 'cases.json').read_text())
        replacement = json.loads((args.os9_run / 'cases.json').read_text())
        def without_budgets(cases):
            cases=json.loads(json.dumps(cases))
            for case in cases:
                for vector in case['vectors']:vector.pop('simulated_seconds',None)
            return cases
        assert without_budgets(original)==without_budgets(replacement), 'requalification changed sources, inputs or expected outputs'
        old_build=json.loads((old/'build.json').read_text())
        new_build=json.loads((args.os9_run/'build.json').read_text())
        for key in ['source_sha256','snapshot_sha256']:
            assert old_build[key]==new_build[key], 'requalification changed compiler/runtime/library bytes'
        previous=json.loads((old/'summary.json').read_text())
        assert all(r['status'] in ['PASS','TIMEOUT'] for r in previous['results']), 'budget change cannot replace semantic failures'
        prior_os9=dict(evidence_root=str(old),reason='explicit budget-only full requalification; identical compiler/runtime, source and logical oracles',
                       prior_timeouts=[dict(id=r['id'],opt=r['opt'],profile=r['profile']) for r in previous['results'] if r['status']=='TIMEOUT'])
    for platform in ['decb', 'hdbdos', 'os9']:
        tool = 'tools/report_std_os9.py' if platform == 'os9' else 'tools/report_std.py'
        path = work / ('std-' + platform + '.json')
        campaign=args.os9_run if platform=='os9' and args.os9_run else args.std_run/('std-'+platform)
        command([py, tool, campaign, '--output', path])
        reports[platform] = json.loads(path.read_text())
    rom = work / 'rom.json'
    command([py, 'tools/report_results.py', '--target', 'rom', '--results-dir', args.rom_run,
             '--output', rom])
    panic = work / 'rom-extra-panic.json'
    command([py, 'tools/report_results.py', '--target', 'rom', '--suite', 'panic',
             '--results-dir', args.panic_run, '--output', panic])
    command([py, 'tools/report_benchmarks.py', args.bench_run])
    parser_report = work / 'parser.json'
    command([py, 'tools/report_os9_parser.py', args.parser_run, '--output', parser_report])
    # Export only after all the independent evidence audits passed.
    results = ROOT / 'tests/results'
    benchmark_results = ROOT / 'benchmarks/results'
    (results/('compiler-checks-'+args.date+'.json')).write_text(json.dumps(compiler_checks,indent=2)+'\n')
    for platform in reports:
        shutil.copyfile(work / ('std-' + platform + '.json'), results / ('std-' + platform + '-' + args.date + '.json'))
    shutil.copyfile(rom, results / ('rom-std-increment-' + args.date + '.json'))
    shutil.copyfile(panic, results / ('rom-panic-replay-' + args.date + '.json'))
    for extension in ['json', 'csv']:
        shutil.copyfile(parser_report.with_suffix('.' + extension), benchmark_results / ('parser-os9-' + args.date + '.' + extension))
    csv = benchmark_results / (args.date + '.csv')
    shutil.copyfile(args.bench_run / 'measurements.csv', csv)
    metadata = dict(date=args.date, timezone='America/Sao_Paulo',
                    command='python3 tools/benchmark.py --repeat 3 --jobs 4 --output ' + str(args.bench_run),
                    audit_command='python3 tools/report_benchmarks.py ' + str(args.bench_run),
                    audit=json.loads((args.bench_run / 'audit-summary.json').read_text()),
                    provenance=json.loads((args.bench_run / 'provenance.json').read_text()),
                    calibration=json.loads((args.bench_run / 'calibration/calibration.json').read_text()),
                    csv_sha256=hashlib.sha256(csv.read_bytes()).hexdigest())
    csv.with_suffix('.json').write_text(json.dumps(metadata, indent=2) + '\n')
    plotter = ROOT / '.tools/venv/bin/python'
    charts = ROOT / 'benchmarks/charts' / args.date
    env = dict(os.environ, MPLCONFIGDIR=str(ROOT / 'build/matplotlib-cache'))
    subprocess.run([str(plotter), 'tools/plot_benchmarks.py', '--input', str(csv), '--output', str(charts)], cwd=ROOT, env=env, check=True)
    subprocess.run([str(plotter), 'tools/plot_os9_parser.py', str(benchmark_results / ('parser-os9-' + args.date + '.json')),
                    '--output', str(charts)], cwd=ROOT, env=env, check=True)
    summary = dict(status='PASS', scope='std qualification, ROM regression, kernels and parser profiling',
                   physical_execution='NOT_RUN',
                   superseded_os9=prior_os9,
                   compiler_checks=compiler_checks,
                   standard_library={p: dict(host_executions=r['host_executions'],
                       target_executions=r.get('verified_coco_executions', r.get('verified_os9_executions')),
                       evidence_root=r['evidence_root']) for p, r in reports.items()},
                   rom=json.loads(rom.read_text()), extra_panic_replay=json.loads(panic.read_text()), kernels=metadata['audit'],
                   parser=json.loads(parser_report.read_text()),
                   limitations=['Selected CoCo std platform fork, not upstream std or arbitrary-crate compatibility',
                       'No physical hardware validation in this increment',
                       'Environment/process management, std time, synchronization, threads, networking and unwinding excluded',
                       'Parser timing is the one-second OS-9 guest clock; kernel timings are separately calibrated CPU cycles'])
    (results / ('std-release-' + args.date + '.json')).write_text(json.dumps(summary, indent=2) + '\n')
    print('PASS: reports, CSV and charts exported; physical_execution=NOT_RUN')


if __name__ == '__main__':
    main()
