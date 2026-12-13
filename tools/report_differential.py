#!/usr/bin/env python3
"""Audit a passing generated campaign and retained optimized-operation coverage."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from differential import render, evaluate
from os9 import PROFILES

ROOT=Path(__file__).resolve().parents[1]


def audit(root):
    campaign=json.loads((root/'campaign-summary.json').read_text())
    assert campaign['status']=='PASS' and not campaign['host_only']
    target=campaign['target']
    profile=PROFILES[campaign['profile']]['result_id'] if target=='os9' else target
    llvm_hash=hashlib.sha256((ROOT/'build/llvm/lib/libLLVM.so.24.0git').read_bytes()).hexdigest()
    digests=set();vectors=0;phis=[]
    for seed in campaign['seeds']:
        folder=root/f'seed-{seed["seed"]:08x}'
        program=json.loads((folder/'program.json').read_text())
        source=(folder/'generated.rs').read_text()
        assert source==render(program) and program['seed']==seed['seed']
        digest=hashlib.sha256(source.split('\n',1)[1].encode()).hexdigest()
        assert digest==seed['source_body_sha256']
        digests.add(digest)
        case=json.loads((folder/'cases.json').read_text())[0]
        assert all(v['expected']==evaluate(program,*v['input']) for v in case['vectors'])
        results=json.loads((folder/'results'/(profile+'-summary.json')).read_text())
        assert len(results)==2 and {r['optimization'] for r in results}=={'0','2'}
        for result in results:
            assert result['status']==result['host']=='PASS' and result['overflow_checks']=='on'
            assert result['source_sha256']==hashlib.sha256(source.encode()).hexdigest()
            assert result['compiler_llvm_sha256']==llvm_hash, 'stale/different LLVM library'
            config_folder=folder/'results'/profile/case['id']/('O'+result['optimization'])
            if target=='rom':
                rom_hash=hashlib.sha256((config_folder/'test.rom').read_bytes()[:0x3f00]).hexdigest()
            assert len(result['vectors'])==len(case['vectors'])
            for actual,vector in zip(result['vectors'],case['vectors']):
                assert actual['input']==vector['input'] and actual['expected']==actual['actual']==vector['expected']
                assert actual['verified'] and actual['status']=='PASS'
                if target=='os9':
                    assert actual['completed'] and actual['child_exit']==0 and actual['locations']
                    assert bytes.fromhex(actual['output_hex'])==vector['expected'].to_bytes(4,'big')
                else:
                    assert actual['result_canaries']
                    if target=='rom':assert actual['returned_from_main'] and actual['rom_sha256']==rom_hash
                    else:assert actual['returned_to_basic']
                vectors+=1
        ir=(folder/'results'/profile/case['id']/'O2/regression.ll').read_text()
        if program['version']==2:
            assert re.search(r'call[^\n]*cross_support[^\n]*combine',ir),'cross-crate call disappeared'
            assert re.search(r'call[^\n]*i16 %[\w.]+\(',ir),'indirect call disappeared'
        assert re.search(r'call[^\n]*@differential_mix\(',ir), 'call optimized away'
        assert re.search(r'getelementptr[^\n]*i16[^\n]*%',ir), 'indexed memory optimized away'
        count=len(re.findall(r'\bphi i16\b',ir))
        assert count>=3,'loop-carried values optimized away'
        phis.append(count)
    assert len(digests)==campaign['unique_source_bodies']==campaign['seed_count']==len(campaign['seeds'])
    assert vectors==campaign['verified_target_vectors']
    return dict(status='PASS',seeds=len(digests),verified_target_vectors=vectors,llvm_sha256=llvm_hash,
                optimized_cases_with_calls_indexed_memory_and_loop_joins=len(phis),
                word_phi_range=[min(phis),max(phis)])


if __name__=='__main__':
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('results',type=Path)
    args=parser.parse_args()
    report=audit(args.results.resolve())
    (args.results/'coverage-audit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
