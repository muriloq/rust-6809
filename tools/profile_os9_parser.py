#!/usr/bin/env python3
"""Measure the unchanged f64 boundary corpus with OS-9's one-second guest clock.

Only a generated diagnostic copy gains before/after clock markers. Original
runtime inputs, assertions and explicit IEEE expected bits remain in place.
This is elapsed guest-clock time, including interrupt/scheduler activity, not
calibrated instruction cycles. Each interval has approximately +/-1 s quantization.
"""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

from native_cc import compile_c, driver
from os9 import execute_os9
from test_std_os9 import command, validate

ROOT = Path(__file__).resolve().parents[1]


def instrument(source):
    literals = re.findall(r'^\s*\("([^"\n]*)",0x[0-9a-f]+u64\),', source, re.M)
    if not literals:
        raise ValueError('boundary vector corpus not found')
    replacements = {
        'fn main(){': 'unsafe extern "C" {fn coco_parser_mark(n:u16);}\nfn main(){',
        '  let actual=s[offset..].parse::<f64>().unwrap().to_bits();':
            '  unsafe{coco_parser_mark(2*index as u16)};\n'
            '  let actual=s[offset..].parse::<f64>().unwrap().to_bits();\n'
            '  unsafe{coco_parser_mark(2*index as u16+1)};',
    }
    for old, new in replacements.items():
        if source.count(old) != 1:
            raise ValueError('parser marker anchor changed')
        source = source.replace(old, new)
    return source, literals


def intervals(packet, count):
    if len(packet) != 8 + count * 12 or packet[:4] != b'P64T' or packet[-4:] != b'P64T':
        raise ValueError('missing/malformed guest-clock measurements')
    result = []
    for index in range(count):
        start = list(packet[4 + index * 12:10 + index * 12])
        end = list(packet[10 + index * 12:16 + index * 12])
        if any(t[3] >= 24 or t[4] >= 60 or t[5] >= 60 for t in [start, end]):
            raise ValueError('invalid guest clock')
        second = lambda t: t[3] * 3600 + t[4] * 60 + t[5]
        elapsed = (second(end) - second(start)) % 86400
        result.append(dict(index=index, start_os9_time=start, end_os9_time=end,
                           elapsed_guest_seconds=elapsed))
    return result


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--sysroot', type=Path, default=ROOT / 'build/std-os9/sysroot')
    parser.add_argument('--profile', nargs='+', default=['nitros9-l2', 'tandy-l2'],
                        choices=['nitros9-l2', 'tandy-l2'])
    parser.add_argument('--opt', nargs='+', default=['0', '2'], choices=['0', '2'])
    parser.add_argument('--repeat', type=int, default=3)
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists() or args.repeat < 1:
        parser.error('use a fresh directory and positive repeat count')
    out.mkdir(parents=True)
    source = ROOT / 'tests/std/float_parse_boundaries64.rs'
    text, literals = instrument(source.read_text())
    (out / 'probe.rs').write_text(text)
    shutil.copyfile(ROOT / 'tests/std/support.rs', out / 'support.rs')
    wrapper = (ROOT / 'tests/adapters/std_os9_main.c').read_text()
    helper = '''
#define STAMPS @COUNT@
static unsigned char times[STAMPS*6],seen[STAMPS];
static int clock_error;
void coco_parser_mark(unsigned n){
 if(n>=STAMPS){clock_error=1;return;}
 if(seen[n]++ || _os_getime(times+n*6))clock_error=1;
}
static int profile_write(void){
 unsigned i,offset=0;int fd,n;
 for(i=0;i<STAMPS;i++)if(seen[i]!=1)return -1;
 if(clock_error)return -1;
 fd=open("/dd/profile",O_WRONLY|O_CREAT|O_TRUNC,3);
 if(fd<0 || write(fd,"P64T",4)!=4)return -1;
 while(offset<sizeof times){n=write(fd,times+offset,sizeof times-offset);if(n<=0)return -1;offset+=n;}
 if(write(fd,"P64T",4)!=4)return -1;
 return close(fd);
}
'''.replace('@COUNT@', str(len(literals) * 2))
    wrapper = wrapper.replace('int __wrap_main(int argc,char **argv){', helper + '\nint __wrap_main(int argc,char **argv){')
    wrapper = wrapper.replace('status=__real_main(argc,argv);',
                              'status=__real_main(argc,argv);\n if(!status && profile_write())return 107;')
    (out / 'entry.c').write_text(wrapper)
    reports = []
    for profile in args.profile:
        for opt in args.opt:
            folder = out / profile / ('O' + opt)
            folder.mkdir(parents=True)
            obj = folder / 'entry.o'
            compile_c(driver('os9'), out / 'entry.c', obj, '2', folder / 'native.log',
                      os9=True, extra_flags=['-DOS9_COCO3=1'])
            command([sys.executable, ROOT / 'tools/rustc_std.py', out / 'probe.rs',
                     '--sysroot', args.sysroot.resolve(), '--output', folder / 'package', '--opt', opt,
                     '--link-arg=' + str(obj), '--link-arg=' + str(ROOT / 'tests/adapters/os9_locations.S'),
                     '--link-arg=-Wl,--wrap=main', '--link-arg=-DOS9_COCO3=1'], folder / 'build.log')
            shutil.copyfile(folder / 'package/test.os9', folder / 'test.os9')
            flags = ['-mcpu=mc6809', '-O2', '-Wl,--gc-sections', '-Wl,--defsym=__heap_size=128',
                     '-Wl,--defsym=__os9_mem_request=4096']
            command([driver('os9'), *flags, ROOT / 'runtime/os9_supervisor.c', ROOT / 'runtime/os9_supervisor.S',
                     '-o', folder / 'runner.os9'], folder / 'build.log')
            command([driver('os9'), *flags, '-DOS9_EMULATOR_COMPLETE=1', ROOT / 'runtime/os9_completion.c',
                     '-o', folder / 'finish.os9'], folder / 'build.log')
            vector = dict(stdin_hex='4b', simulated_seconds=1200, startup_prefix='chd /dd\r',
                          collect_files=['errors', 'profile'], reserve_std_space=True, expected_exit=0,
                          target_output_contains=['PASS:float_parse_boundaries64'])

            def check(files, v):
                result = validate(files, v)
                if result['verified']:
                    result['measurements'] = intervals(files.get('profile', b''), len(literals))
                    if not sum(m['elapsed_guest_seconds'] for m in result['measurements']):
                        raise ValueError('guest clock did not advance; timing unverified')
                return result

            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
                rows = execute_os9(folder, [vector] * args.repeat, profile=profile,
                                   validator=check, executor=executor)
            passed = all(row.get('verified') for row in rows)
            reports.append(dict(profile=profile, opt=opt, status='PASS' if passed else 'FAIL', results=rows,
                                artifact_sha256=hashlib.sha256((folder / 'test.os9').read_bytes()).hexdigest()))
            print(profile, opt, reports[-1]['status'], flush=True)
    report = dict(status='PASS' if all(r['status'] == 'PASS' for r in reports) else 'FAIL',
                  scope='instrumented diagnostic copy; elapsed OS-9 clock seconds, not CPU cycles',
                  quantization_seconds=1, repeated=args.repeat, input_hex='4b',
                  source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(), vectors=literals,
                  build=json.loads((args.sysroot.resolve().parent / 'build.json').read_text()), results=reports)
    (out / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
