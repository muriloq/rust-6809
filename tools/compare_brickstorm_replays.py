#!/usr/bin/env python3
"""Compare matched XRoar framebuffer hashes and complete frame-cycle totals."""
import argparse
import json
from pathlib import Path


def read_cases(path):
    return {case['name']:case for case in json.loads(path.read_text())['cases']}


def totals(frames):
    phases=('simulation','audio','render','sync_and_loop','total')
    return {phase:sum(frame[phase]for frame in frames)for phase in phases}


def compare(before,after):
    reference=read_cases(before)
    candidate=read_cases(after)
    assert reference.keys()==candidate.keys()
    cases=[]
    for name,case in reference.items():
        a=case['samples']
        b=candidate[name]['samples']
        assert len(a)==len(b)
        assert case['basic_return']==candidate[name]['basic_return']=='PASS'
        for x,y in zip(a,b):
            for field in ('frame','balls','drops','collision_notes','paddle_width','pixels_sha256'):
                assert x[field]==y[field],(name,x['frame'],field,x[field],y[field])
        dense='three_ball' in name or name in ('late_dense_bricks','stress_plus_newest_note')
        indexes=[i for i in range(2,len(a))if not dense or a[i]['balls']==3]
        assert indexes,name
        before_samples=[a[i]for i in indexes]
        after_samples=[b[i]for i in indexes]
        before_totals=totals(before_samples)
        after_totals=totals(after_samples)
        reductions={phase:100*(1-after_totals[phase]/value)for phase,value in before_totals.items()}
        cases.append(dict(workload=name,matched_frames=len(a),timed_frames=len(indexes),three_balls_only=dense,
                          before=before_totals,after=after_totals,reduction_percent=reductions,
                          before_worst_frame=max(x['total']for x in before_samples),
                          after_worst_frame=max(x['total']for x in after_samples)))
    return cases


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--root',required=True,type=Path)
    root=parser.parse_args().root
    rows=[]
    for before,after in [('baseline','regular'),('control-multi','multiball')]:
        rows.extend(compare(root/before/'timing/benchmark.json',root/'final-release'/after/'timing/benchmark.json'))
    result=dict(status='PASS',matched_frames=sum(row['matched_frames']for row in rows),cases=rows)
    (root/'comparison.json').write_text(json.dumps(result,indent=2)+'\n')
    for row in rows:
        print(row['workload'],row['timed_frames'],f"{row['reduction_percent']['total']:.2f}% fewer cycles",
              row['before_worst_frame'],row['after_worst_frame'])


if __name__=='__main__':
    main()
