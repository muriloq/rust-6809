"""Reaudit an earlier full gate against current linked inputs; never call it a rerun."""
import json
from pathlib import Path
from test_no_std import ROOT,audit_smoke,sha


def reaudit(folder):
    summary=folder/'summary.json';old=json.loads(summary.read_text())
    if old['status']!='PASS':raise ValueError('baseline was not PASS')
    groups=[]
    for stage in old['stages']:
        cmd=stage['command']
        if 'tools/smoke.py' not in cmd:continue
        if stage['status']!='PASS':raise ValueError('baseline stage was not PASS')
        def arg(key):return cmd[cmd.index(key)+1]
        profile=arg('--os9-profile') if '--os9-profile'in cmd else 'hdbdos'
        ids=[cmd[i+1]for i,v in enumerate(cmd)if v=='--case']
        groups.append((Path(arg('--results-dir')),ROOT/arg('--manifest'),ids,profile))
    for profile in ['hdbdos','nitros9-l1','nitros9-l2']:
        campaign=folder/('differential-'+profile)
        data=json.loads((campaign/'campaign-summary.json').read_text())
        if data['status']!='PASS':raise ValueError('differential baseline was not PASS')
        for seed in data['seeds']:
            path=Path(seed['folder']);groups.append((path/'results',path/'cases.json',None,profile))
    records=[];mapped=[];sources={};vectors=0;panics=0
    for path,manifest,ids,profile in groups:
        rs,ss,vs,ps=audit_smoke(path,manifest,ids,profile)
        records+=rs;vectors+=vs;panics+=ps
        if manifest.name=='no_std_combinations.json':mapped+=rs;sources.update(ss)
    key=lambda r:(r['profile'],r['id'],r['opt'])
    # JSON stores addressing-mode tuples as lists; compare the serialized
    # evidence representation without discarding any value or field.
    actual={key(r):json.loads(json.dumps(r)) for r in records};expected={key(r):r for r in old['records']}
    if len(actual)!=len(records)or actual!=expected:
        changes=[(k,actual.get(k),expected.get(k)) for k in set(actual)|set(expected) if actual.get(k)!=expected.get(k)]
        raise ValueError('baseline raw results differ from recorded full gate: '+str((len(records),len(old['records']),changes[:2])))
    report=dict(status='PASS',mode='REAUDITED_EXISTING_EXECUTIONS',configurations=len(records),verified_target_executions=vectors,verified_expected_panics=panics,summary_sha256=sha(summary),source=str(folder))
    return report,mapped,sources
