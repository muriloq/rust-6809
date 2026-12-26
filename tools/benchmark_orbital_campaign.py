#!/usr/bin/env python3
"""Paired renderer campaign over all routes, selected laps, caps and inputs."""
import argparse
import hashlib
import json
import os
from pathlib import Path

from benchmark_orbital_blitters import execute

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--build-root',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--modes',nargs='+',choices=['pmode3','pmode4'],default=['pmode3','pmode4'])
    p.add_argument('--caps',nargs='+',type=int,choices=range(2,6),default=[2,5])
    p.add_argument('--waves',nargs='+',type=int,choices=range(1,19),default=list(range(1,19)))
    p.add_argument('--laps',nargs='+',type=int,default=[2])
    p.add_argument('--policies',nargs='+',choices=['alternating','left','right','still'],default=['alternating'])
    p.add_argument('--frames',type=int,default=145)
    a=p.parse_args()
    if a.frames<1 or not all(1<=lap<=65535 for lap in a.laps):p.error('invalid frame/lap count')
    a.output.mkdir(parents=True,exist_ok=False)
    os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
    report=dict(status='RUNNING',configuration='matching release opt-level=s, fat LTO, specialized blitter, triangle music, blitter-ab, no opening/panic locations',
                workload='Initialize selected wave/lap/cap only; normal gameplay until frame budget or terminal screen; short routes need not saturate cap',
                source_sha256={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest()for f in [*sorted((ROOT/'examples/orbital-patrol/src').glob('*.rs')),ROOT/'examples/orbital-patrol/src/lettering.S',ROOT/'tools/pack_orbital_hud.py',Path(__file__).resolve(),ROOT/'tools/benchmark_orbital_blitters.py']},pairs=[])
    (a.output/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    for mode in a.modes:
        manifests=[json.loads((a.build_root/f'{v}-{mode}'/'manifest.json').read_text())for v in ('before','after')]
        for key in set(manifests[0])|set(manifests[1]):
            if key not in ('disk_sha256','game_bytes'):
                assert manifests[0][key]==manifests[1][key],key
        assert manifests[0]['blitter_ab'] and manifests[0]['mode']==mode
        for lap in a.laps:
            for wave in a.waves:
                for policy in a.policies:
                    for cap in a.caps:
                        golden=None;results=[]
                        for version in ('before','after'):
                            folder=a.output/f'{version}-{mode}-lap{lap}-wave{wave}-cap{cap}-{policy}';folder.mkdir()
                            result,golden=execute(a.build_root/f'{version}-{mode}',folder,cap,a.frames,golden,
                                                  allow_transitions=True,start_wave=wave-1,start_lap=lap,policy=policy,require_saturation=False)
                            results.append(result)
                        pair=dict(mode=mode,wave=wave,lap=lap,cap=cap,policy=policy,before=results[0],after=results[1],
                                  cycle_reduction_percent={key:100*(1-results[1]['summary'][key]['mean']/results[0]['summary'][key]['mean'])for key in ('simulation_audio','render','sync_copy','total')})
                        report['pairs'].append(pair)
                        (a.output/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
                        print('PAIR PASS',mode,'lap',lap,'wave',wave,'cap',cap,policy,'frames',results[0]['frames'],'saturated',results[0]['saturated_frames'],'cycle %',pair['cycle_reduction_percent'],flush=True)
    report['status']='PASS';report['paired_frames']=sum(pair['before']['frames']for pair in report['pairs'])
    (a.output/'summary.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
