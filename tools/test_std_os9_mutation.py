#!/usr/bin/env python3
"""Reintroduce the legacy rmdir bug in a link-only, isolated negative control."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
from native_cc import driver, compile_c
from os9 import execute_os9
from test_std_os9 import command, validate
ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True, help='verified Tandy os9_remove_dir/O2 case')
    parser.add_argument('--sysroot', type=Path, required=True)
    args = parser.parse_args()
    baseline = json.loads((args.baseline / 'result.json').read_text())
    source = ROOT / 'tests/std/os9_remove_dir.rs'
    assert baseline['id'] == 'os9_remove_dir' and baseline['profile'] == 'tandy-l2'
    assert baseline['verified'] and baseline['host'] == 'PASS'
    assert baseline['source_sha256'] == hashlib.sha256(source.read_bytes()).hexdigest()
    if args.output.exists():parser.error('use a fresh output directory')
    out = args.output.resolve();out.mkdir(parents=True)
    (out / 'mutant.c').write_text('#include <unistd.h>\nint __wrap_coco_std_rmdir(const char *p){return rmdir(p);}\n')
    compile_c(driver('os9'), out / 'mutant.c', out / 'mutant.o', '2', out / 'build.log', os9=True)
    link = [str(args.baseline.resolve() / 'entry.o'), str(ROOT / 'tests/adapters/os9_locations.S'),
            '-DOS9_COCO3=1', '-Wl,--wrap=main', str(out / 'mutant.o'), '-Wl,--wrap=coco_std_rmdir']
    command([sys.executable, ROOT / 'tools/rustc_std.py', source, '--output', out / 'package', '--opt', '2',
             '--sysroot', args.sysroot.resolve(), *['--link-arg=' + value for value in link]], out / 'build.log')
    shutil.copyfile(out / 'package/test.os9', out / 'test.os9')
    for name in ['runner.os9', 'finish.os9']:shutil.copyfile(args.baseline / name, out / name)
    vector = dict(stdin_hex='4b', expected_exit=0, target_output_contains=['PASS:os9_remove_dir'],
                  collect_files=['errors'], reserve_std_space=True, startup_prefix='chd /dd\r')
    result = execute_os9(out, [vector], profile='tandy-l2', validator=validate)[0]
    detected = (result['status'] == 'PANIC_OR_TRAP' and result.get('completed')
                and result.get('child_exit') == 101 and not result['verified'])
    report = dict(status='PASS' if detected else 'FAIL', mutation='link-only reversion to SDK rmdir/SS.FD',
                  detected=detected, original_source_sha256=baseline['source_sha256'],
                  positive_control=str(args.baseline.resolve()), baseline_artifact_sha256=baseline['artifact_sha256'],
                  evidence_root=str(out), result=result)
    (out / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
    print(report['status'], 'legacy rmdir mutant', result['status'])
    return 0 if detected else 1


if __name__ == '__main__':raise SystemExit(main())
