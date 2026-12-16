#!/usr/bin/env python3
"""Compiler-resolved core/alloc declarations, codegen probes and bounded evidence.

No declaration count is a correctness claim. The reference is pinned compiler
metadata, not a regex parser. Unlisted/implicit trait impls and primitive methods
are explicitly outside this traversal's completeness claim.
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from std_api_inventory import build_driver, invoke
from no_std_api_coverage import capture, audit_evidence, qualify_exports

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def classify(row, qualified):
    evidence = qualified.get(row['path'], [])
    return dict(row, api_status='DECLARED',
                execution_status='BOUNDED_CASES_EXECUTED' if evidence else 'NOT_QUALIFIED',
                bounded_cases=evidence)


def expected_probe_status(spec, platform):
    return spec.get('expect_by_target', {}).get(platform, spec['expect'])


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--evidence', type=Path, help='current audited no_std gate execution-evidence.json')
    p.add_argument('--coverage', type=Path, default=ROOT/'tests/no_std_api_coverage.json',
                   help='case-specific typed-call witnesses to qualify')
    a = p.parse_args()
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    driver, info = build_driver(out)
    env = dict(os.environ, RUSTC_BOOTSTRAP='1', COCO_API_CRATES='core,alloc')
    specs = json.loads((ROOT/'tests/no_std_api_probes.json').read_text())
    evidence = json.loads(a.evidence.read_text()) if a.evidence else {'cases': []}
    if a.evidence:
        if evidence.get('status') != 'PASS' or evidence.get('llvm_sha256') != info['llvm_sha256']:
            raise ValueError('execution evidence is not PASS on the current LLVM')
        for name, digest in evidence['source_sha256'].items():
            if sha(ROOT/name) != digest:
                raise ValueError('stale execution source: '+name)
    catalog_path=a.coverage.resolve()
    catalog=json.loads(catalog_path.read_text()) if a.evidence else []
    typed={}
    if catalog:
        audit_evidence(evidence,catalog)
        typed=capture(driver,out/'typed-calls',evidence,catalog)
    results = {}
    for platform in ('decb', 'os9'):
        folder = out/platform
        folder.mkdir()
        target = ROOT/f'targets/mc6809-unknown-{platform}.json'
        sysroot = ROOT/'build/sysroot'
        probe = folder/'metadata.rs'
        probe.write_text('#![no_std]\nextern crate alloc;\n')
        flags = ['-Zunstable-options', '--edition=2024', '--crate-type=rlib',
                 '--target', target, '--sysroot', sysroot, '-Cpanic=abort']
        rows = invoke([driver, *flags, '--emit=metadata', probe, '--out-dir', folder], folder/'exports.log', env)
        if not any(r['path'].startswith('core::') for r in rows) or not any(r['path'].startswith('alloc::') for r in rows):
            raise ValueError('empty compiler export inventory')
        compiled = []
        qualified = qualify_exports(rows,typed.get(platform,[]))
        for spec in specs:
            if platform not in spec.get('targets', ['decb','os9']):
                compiled.append(dict(id=spec['id'],status='NOT_APPLICABLE',api_paths=spec['api_paths'],
                                     execution_status='NOT_APPLICABLE',cases=[]))
                continue
            source = folder/(spec['id']+'.rs')
            source.write_text('#![no_std]\n'+spec.get('attributes', '')+'\nextern crate alloc;\n'+spec['body']+'\n')
            cmd = [ROOT/'build/rust/host/stage1/bin/rustc', *flags, '-Copt-level=2',
                   '--emit=obj,llvm-ir', source, '--out-dir', folder]
            r = subprocess.run(list(map(str, cmd)), cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
            (folder/(spec['id']+'.log')).write_text(r.stdout+r.stderr)
            status = 'COMPILED' if r.returncode == 0 else 'COMPILE_FAIL'
            expected = expected_probe_status(spec, platform)
            if expected == 'COMPILED' and r.returncode:
                raise RuntimeError('unexpected codegen failure: '+platform+'/'+spec['id'])
            if expected == 'UNSUPPORTED':
                if not r.returncode or spec['diagnostic'] not in r.stderr:
                    raise RuntimeError('unsupported probe changed; investigate: '+spec['id'])
                status = 'UNSUPPORTED'
            cases = [c for c in evidence['cases'] if c['target'] == platform and c['id'] in spec.get('cases', [])]
            compiled.append(dict(id=spec['id'], status=status, api_paths=spec['api_paths'],
                                 execution_status='COMPILE_PROBE_ONLY',
                                 cases=cases, command=list(map(str, cmd)), source_sha256=sha(source)))
        entries = [classify(r, qualified) for r in rows if r['record'] == 'actual' and not r.get('hidden')]
        (folder/'entries.json').write_text(json.dumps(entries, indent=2)+'\n')
        libs = sysroot/f'lib/rustlib/mc6809-unknown-{platform}/lib'
        results[platform] = dict(entries=len(entries),
            by_crate=dict(collections.Counter(r['path'].split('::')[0] for r in entries)),
            not_qualified=sum(r['execution_status'] == 'NOT_QUALIFIED' for r in entries),
            bounded_cases_executed=sum(r['execution_status'] == 'BOUNDED_CASES_EXECUTED' for r in entries),
            intrinsic_candidates=[r['path'] for r in entries if r['path'].startswith('core::intrinsics::')],
            typed_call_sites=len(typed.get(platform,[])), typed_api_identities=len({c['callee_hash'] for c in typed.get(platform,[])}),
            typed_calls_without_export=sorted({c['callee'] for c in typed.get(platform,[]) if c['callee_hash'] not in {r.get('def_path_hash') for r in rows}}),
            probes=compiled, library_sha256={n:sha(libs/n) for n in ['libcore.rlib', 'liballoc.rlib']})
    result = dict(status='PASS', driver=info, targets=results,
                  pins=json.loads((ROOT/'toolchain.lock.json').read_text()),
                  scope='Compiler export identities plus object codegen probes. Execution mappings require audited raw vectors/binaries, reachable typed callsites, concrete type arguments and per-case assertions. Compiled probe bundles never qualify API families.',
                  limitations=['Not an exhaustive upstream API diff', 'Implicit trait impls, primitive inherent methods and unexpanded macros are not completely enumerated', 'NOT_QUALIFIED does not mean unsupported', 'Dynamic vtable-dispatched trait methods are execution-tested but are not direct typed HIR callsites in this inventory', 'Native atomic probes exclude the optional portable-atomic/Arc provider', 'Floating-point comparisons/conversions beyond recorded cases remain unqualified'],
                  layout_gaps=['Unlisted repr(Rust) layouts/niches', 'Unlisted packed/aligned aggregate ABIs', 'Variadics and SIMD ABIs'],
                  source_sha256={n:sha(ROOT/n) for n in ['tools/core_alloc_inventory.py', 'tools/no_std_api_coverage.py', 'tools/api/std_api_driver.rs', 'tests/no_std_api_probes.json', str(catalog_path.relative_to(ROOT))]})
    (out/'summary.json').write_text(json.dumps(result, indent=2)+'\n')
    lines = ['# core/alloc qualification inventory', '', result['scope'], '',
             '| Target | Declared paths | Bounded execution evidence | Not qualified |', '|---|---:|---:|---:|']
    for target, r in results.items():
        lines.append(f"| {target} | {r['entries']} | {r['bounded_cases_executed']} | {r['not_qualified']} |")
    lines += ['', '## Code-generation probes', '', '| Probe | DECB | OS-9 |', '|---|---|---|']
    for index, spec in enumerate(specs):
        lines.append('| '+spec['id']+' | '+' | '.join(results[t]['probes'][index]['status'] for t in results)+' |')
    lines += ['', '## Typed execution witnesses', '', '| Case | Bounded assertion witness |', '|---|---|']
    for binding in catalog:
        lines.append('| '+binding['id']+' | '+binding['scope']+' |')
    lines += ['', 'Type arguments and receivers are retained per callsite in `typed-calls/`; declaration aliases share identities and are not independent functions. Const layout observations are checked by the cases but excluded from the runtime-call count.', '', '## Limits', '', *['- '+s for s in result['limitations']], '', '## Layouts still needing qualification', '', *['- '+s for s in result['layout_gaps']], '']
    (out/'report.md').write_text('\n'.join(lines))
    print('PASS: compiler declarations, codegen probes and explicit qualification gaps')


if __name__ == '__main__':
    main()
