#!/usr/bin/env python3
"""Audit parser footprint changes against unchanged program bodies and oracles."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def region(folder):
    for line in (folder/'package/program.map').read_text().splitlines():
        if line.rstrip().endswith('__bss_end = .'):
            return int(line.split()[0],16)-0x2700
    raise ValueError('missing BSS boundary')


def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('before',type=Path);p.add_argument('after',type=Path);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    out=args.output.resolve();out.parent.mkdir(parents=True,exist_ok=True)
    audit=out.with_name(out.stem+'-execution.json')
    subprocess.run([sys.executable,str(ROOT/'tools/report_std.py'),str(args.after),'--output',str(audit)],check=True)
    old=json.loads((args.before/'summary.json').read_text());new=json.loads((args.after/'summary.json').read_text())
    old={(r['id'],r['opt']):r for r in old['results']};new={(r['id'],r['opt']):r for r in new['results']};rows=[]
    for opt in ['0','2']:
        previous=old[('float_parse64',opt)];current=new[('float_parse64',opt)]
        for key in ['source_sha256','input_hex','expected_exit','expected_output','requires']:
            if previous[key]!=current[key]:raise SystemExit('parser footprint changed its oracle or body: '+key)
        a=args.before/'float_parse64'/('O'+opt);b=args.after/'float_parse64'/('O'+opt)
        before=region(a);after=region(b)
        if 'POWER_OF_FIVE_128' not in (a/'package/program.map').read_text():raise SystemExit('baseline cache not found')
        if 'POWER_OF_FIVE_128' in (b/'package/program.map').read_text():raise SystemExit('compact parser still retains the large cache')
        if before-after<10416 or after>55040:raise SystemExit('expected parser memory reduction absent')
        rows.append(dict(opt=opt,before_region_bytes=before,after_region_bytes=after,saved_bytes=before-after,
                         free_region_bytes=55040-after,large_power_cache_retained=False,
                         source_sha256=current['source_sha256'],before_adapter_sha256=previous['support_sha256'],
                         after_adapter_sha256=current['support_sha256']))
    result=dict(status='PASS',application_region_capacity_bytes=55040,measurements=rows,
                execution_audit=str(audit.relative_to(ROOT)),execution_audit_sha256=hashlib.sha256(audit.read_bytes()).hexdigest(),
                algorithm='upstream core correctly-rounded parse_long_mantissa fallback for all finite decimal inputs',
                tradeoff='slower conversion; no target cycle benchmark claimed',
                notes=['Original parser program bodies, runtime inputs and expected results are identical.',
                       'The shared adapter gained a platform heap-capacity query for the new allocator stress test; both adapter hashes are retained.',
                       'Region includes code/data/direct page/BSS/heap; stack is reserved separately.'])
    out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(rows,indent=2))


if __name__=='__main__':main()
