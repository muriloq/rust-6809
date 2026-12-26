#!/usr/bin/env python3
"""Match console optimization replays by menu option, size and update event."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

def indexed(folder):
    report=json.loads((folder/'summary.json').read_text());assert report['status']=='PASS'
    states=iter((case['option'],i)for case in report['checks']for i,_ in enumerate(case['sizes']))
    rows={};state=None;frame=0
    for timing in report['timings']:
        if timing['event']=='initial':state=next(states);frame=0
        assert state is not None
        rows[(*state,frame)]=timing;frame+=1
    assert next(states,None)is None
    return rows

def main():
    parser=argparse.ArgumentParser(__doc__);parser.add_argument('--root',type=Path,required=True)
    args=parser.parse_args();root=args.root.resolve()
    before=indexed(root/'verify-before');before.update(indexed(root/'verify-before-rest'))
    after=indexed(root/'verify-selected');assert before.keys()==after.keys()
    totals=defaultdict(lambda:dict(updates=0,before_cycles=0,after_cycles=0));pairs=[]
    for key,a in sorted(before.items()):
        b=after[key]
        for field in ['mode','pitch','nominal_columns','event','drawn_cells','visible_cells','swap_synchronized']:
            assert a[field]==b[field],(key,field,a[field],b[field])
        row=dict(option=key[0],size=key[1],update=key[2],mode=a['mode'],pitch=a['pitch'],event=a['event'],before_cycles=a['cycles'],after_cycles=b['cycles'])
        pairs.append(row);total=totals[a['mode']];total['updates']+=1;total['before_cycles']+=a['cycles'];total['after_cycles']+=b['cycles']
    for total in totals.values():total['cycle_reduction_percent']=100*(1-total['after_cycles']/total['before_cycles'])
    sizes={}
    for mode in totals:
        a=(root/'before'/mode/'test.bin').stat().st_size-10;b=(root/'selected'/mode/'test.bin').stat().st_size-10
        sizes[mode]=dict(before_loaded_bytes=a,after_loaded_bytes=b,delta_bytes=b-a)
    snapshots=0
    for folder in ['verify-before','verify-before-rest']:
        for path in(root/folder).glob('option-*-size-*.bin'):
            assert path.read_bytes()==(root/'verify-selected'/path.name).read_bytes(),path
            snapshots+=1
    digest=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    repo=Path(__file__).resolve().parents[1]
    sources=['crates/coco-console/src/native.rs','crates/coco-console/src/display/raster.rs','crates/coco-graphics/src/surface.rs','crates/coco-graphics/src/kernels.rs','crates/coco-graphics/src/lib.rs','crates/coco-graphics/native/kernels.S','crates/coco-video/src/display.rs','crates/coco-video/src/hdb.rs','tools/test_console_viewer.py','tools/report_console_optimizations.py']
    result=dict(status='PASS',matched_updates=len(pairs),matching_final_snapshots=snapshots,modes=totals,linked_sizes=sizes,updates=pairs,source_sha256={name:digest(repo/name)for name in sources},before_disk_sha256=digest(root/'before/console-viewer.dsk'),after_disk_sha256=digest(root/'selected/console-viewer.dsk'),scope='Complete console update intervals including presentation; excludes idle input waits and BASIC loading. Every update independently compared with the pixel oracle. No LLVM A/B or exhaustive application-performance claim.')
    (root/'comparison.json').write_text(json.dumps(result,indent=2)+'\n')
    for mode,total in totals.items():print(mode,total['updates'],f"{total['cycle_reduction_percent']:.3f}% fewer cycles",f"{sizes[mode]['delta_bytes']:+d} linked bytes")
    print(root/'comparison.json')

if __name__=='__main__':main()
