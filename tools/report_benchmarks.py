#!/usr/bin/env python3
"""Audit retained benchmark correctness, calibration, repeats and stack traces.

Export every timed workload as CSV. Never publish timing for a partial run.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re

from bench_measure import delta_cycles, trace_stack
from benchmark import footprint, measured_vectors

ROOT=Path(__file__).resolve().parents[1]


def audit(root):
    report=json.loads((root/'summary.json').read_text())
    provenance=json.loads((root/'provenance.json').read_text())
    assert report['status']=='PASS', 'benchmark run did not pass'
    assert provenance.get('sources'), 'missing source snapshots'
    for name,digest in provenance['sources'].items():
        assert hashlib.sha256((root/'sources'/name).read_bytes()).hexdigest()==digest, 'changed snapshot: '+name
        if name.startswith(('benchmarks/cases/','runtime/','targets/')) or name in ['benchmarks/types.h','benchmarks/transport.c','benchmarks/markers.c']:
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest, 'stale benchmark input: '+name
    cases={c['id']:c for c in json.loads((root/'sources/tests/cases.json').read_text()) if 'kernels' in c.get('groups',[])}
    current={c['id']:c for c in json.loads((ROOT/'tests/cases.json').read_text()) if c['id'] in cases}
    assert current==cases, 'stale kernel vectors/configuration'
    for name in cases:
        source='tests/cases/'+name+'.rs'
        assert hashlib.sha256((ROOT/source).read_bytes()).hexdigest()==provenance['sources'][source], 'stale Rust kernel: '+name
    library=ROOT/'build/llvm/lib/libLLVM.so.24.0git'
    assert hashlib.sha256(library.read_bytes()).hexdigest()==provenance['llvm_backend']['library_sha256'], 'stale/different LLVM'
    expected={(c,compiler,level) for c in cases for compiler in ['rust','llvm-c','cmoc'] for level in ['0','2']}
    actual=[(r['id'],r['compiler'],r['optimization']) for r in report['results']]
    assert set(actual)==expected and len(actual)==len(expected), 'missing/duplicate configurations'
    cal=report['calibration']
    assert cal['status']=='PASS' and cal['ticks_per_cpu_cycle']==16
    assert [v['cycles'] for v in cal['records'][:3]]==[7,25,77], 'instruction calibration'
    assert cal['records'][3]['peak_stack_bytes_including_return']==135, 'stack calibration'
    for value in cal['records']:
        assert delta_cycles(value['start_ticks'],value['end_ticks'])==value['cycles']
        trace=(root/'calibration'/(value['name']+'.xroar.log')).read_text()
        assert trace_stack(trace,value['caller_sp'],value['entry_sp'])['minimum_sp']==value['minimum_sp']
    rows=[]
    for result in report['results']:
        name,compiler,level=result['id'],result['compiler'],result['optimization']
        folder=root/compiler/name/('O'+level)
        assert result==json.loads((folder/'result.json').read_text()), 'summary/result mismatch'
        assert result['status']=='PASS'
        vectors=cases[name]['vectors']
        correct=json.loads((folder/'correctness.json').read_text())
        assert len(correct)==len(vectors)==result['correctness_vectors']
        for vector,value in zip(vectors,correct):
            assert value['input']==vector['input'] and value['expected']==vector['expected']
            assert value['status']=='PASS' and value['verified'] and value['actual']==vector['expected']
        size=footprint(folder,compiler)
        assert all(result['footprint'][k]==v for k,v in size.items()), 'link-map footprint mismatch'
        empty=footprint(folder/'empty',compiler)
        assert result['footprint']['incremental_linked_rom_bytes_including_helpers']==size['linked_rom_bytes']-empty['linked_rom_bytes']
        wanted=measured_vectors(cases[name])*report['repeat']
        assert len(wanted)==len(result['measured'])
        for index,(vector,value) in enumerate(zip(wanted,result['measured']),1):
            assert value['input']==vector['input'] and value['expected']==value['actual']==vector['expected']
            assert value['status']=='PASS' and value['verified'] and value['result_canaries']
            assert delta_cycles(value['start_ticks'],value['end_ticks'])==value['cycles']
            assert value['entry_registers']['cc']&0x50==0x50 and value['return_registers']['cc']&0x50==0x50
            trace=(folder/f'vector-{index:03}.xroar.log').read_text()
            masks=[int(v,16)&0x50 for v in re.findall(r'^[0-9a-f]{4}\|[^\n]*\bcc=([0-9a-f]{2})\b',trace,re.M)]
            assert masks and all(mask==0x50 for mask in masks), 'interrupts enabled inside measured interval'
            stack=trace_stack(trace,value['caller_sp'],value['entry_sp'])
            assert all(value[k]==v for k,v in stack.items()), 'stack trace mismatch'
        for vector in measured_vectors(cases[name]):
            repeats=[v for v in result['measured'] if v['input']==vector['input']]
            assert len(repeats)==report['repeat']
            assert len({(v['cycles'],v['minimum_sp']) for v in repeats})==1, 'unstable repetition'
            value=repeats[0]
            rows.append(dict(kernel=name,compiler=compiler,opt=level,a=vector['input'][0],b=vector['input'][1],c=vector['input'][2],
                expected=vector['expected'],cycles=value['cycles'],repetitions=len(repeats),
                peak_kernel_stack_bytes=value['peak_stack_bytes_including_return'],
                peak_total_stack_bytes=value['peak_total_stack_during_kernel_bytes'],**result['footprint']))
    return rows


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('results',type=Path)
    args=parser.parse_args()
    rows=audit(args.results.resolve())
    with (args.results/'measurements.csv').open('w') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader();writer.writerows(rows)
    original=json.loads((args.results/'summary.json').read_text())
    summary=dict(status='PASS',configurations=len(original['results']),
                 verified_correctness_vectors=sum(r['correctness_vectors'] for r in original['results']),
                 verified_timed_vectors=sum(len(r['measured']) for r in original['results']),
                 distinct_workload_configurations=len(rows),repeat=original['repeat'],
                 auditor_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                 stack_auditor_sha256=hashlib.sha256((ROOT/'tools/bench_measure.py').read_bytes()).hexdigest())
    (args.results/'audit-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(f'PASS: {summary["configurations"]} configurations, {len(rows)} workload measurements; full correctness and calibrated traces audited')


if __name__=='__main__':main()
