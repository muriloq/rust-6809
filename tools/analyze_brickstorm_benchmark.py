#!/usr/bin/env python3
"""Prepare exact packaged binaries, correlate separate traces, and run Ghidra 12.2.

Run after test_brickstorm.py and benchmark_brickstorm.py timing/trace replays.
Artifacts, headless commands, function extents, and unmatched PCs are retained.
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
TRACE = re.compile(r'^([0-9a-f]{4})\|\s*([0-9a-f]+)\s+.*?\bs=([0-9a-f]{4})\b', re.I)


def records(raw):
    """Decode all DECB records; preserve holes and reject malformed envelopes."""
    result = []; offset = 0
    while offset < len(raw):
        kind = raw[offset]; size = int.from_bytes(raw[offset+1:offset+3], 'big'); address = int.from_bytes(raw[offset+3:offset+5], 'big'); offset += 5
        if kind == 255:
            assert size == 0 and offset == len(raw)
            return result, address
        assert kind == 0 and offset + size <= len(raw)
        result.append((address, raw[offset:offset+size])); offset += size
    raise ValueError('missing DECB terminator')


def map_symbols(path):
    result = []; section = ''; segment_end = 0
    for line in path.read_text().splitlines():
        m = re.match(r'^\s*([0-9a-f]+)\s+[0-9a-f]+\s+([0-9a-f]+)\s+\d+ (\s*)(\S.*)$', line)
        if not m: continue
        address, size = int(m[1],16), int(m[2],16); indent, name = m[3],m[4]
        if not indent: section = name
        elif ':(' in name:
            segment_end = address + size
            section = name.split(':(')[-1].rstrip(')')
        elif len(indent) >= 12 and '=' not in name and not name.startswith('.'):
            code = section.startswith('.text')
            result.append(dict(address=address,size=size,name=name,code=code,segment_end=segment_end))
    # For zero-size assembly labels report the interval to the next code label
    # within the same input section, explicitly separate from Ghidra body sizes.
    for index,s in enumerate(result):
        following = next((x['address'] for x in result[index+1:] if x['address']>s['address']),s['segment_end'])
        s['extent'] = s['size'] or max(0,min(following,s['segment_end'])-s['address'])
    return result


def main():
    p=argparse.ArgumentParser(__doc__); p.add_argument('--output',type=Path,default=ROOT/'build/brickstorm-benchmark'); p.add_argument('--ghidra',type=Path,default=Path('/home/muriloq/ghidra_12.2_PUBLIC')); p.add_argument('--module',action='append',choices=['release','opening','instrumented']); a=p.parse_args(); out=a.output.resolve()
    from ebdt_disk import read_files
    disk=(out/'release/brstorm.dsk').read_bytes(); files=read_files(disk)
    release_raw=(out/'release/target/test.bin').read_bytes()
    release_records,release_entry=records(release_raw)
    assert len(release_records)==1 and release_records[0][0]==0x4d00 and release_entry==0x4e00
    body=release_records[0][1]; packaged=files['PROGRAM.DAT']['data']
    assert packaged[:len(body)]==body and not any(packaged[len(body):])
    assert files['INTRO.BIN']['data']==(out/'release/intro.bin').read_bytes()
    metadata={'disk_sha256':hashlib.sha256(disk).hexdigest(),'ghidra':(a.ghidra/'Ghidra/application.properties').read_text(),'modules':{}}
    if a.module and (out/'analysis.json').exists():
        metadata['modules']=json.loads((out/'analysis.json').read_text()).get('modules',{})
    jobs=[('release',release_raw,out/'release/target/program.map',[out/'release-trace/xroar.log'],0x4d00,0x4e00),
          ('opening',files['INTRO.BIN']['data'],out/'release/intro.map',[out/'opening-trace/xroar.log'],0x2800,0x2800),
          ('instrumented',(out/'instrumented-target/test.bin').read_bytes(),out/'instrumented-target/program.map',list((out/'instrumented-trace').glob('*.log')),0x4d00,0x4e00)]
    for name,raw,map_path,logs,base,entry in jobs:
        if a.module and name not in a.module:continue
        folder=out/'ghidra'/name; folder.mkdir(parents=True,exist_ok=True)
        chunks,exec_address=records(raw); end=max(addr+len(data) for addr,data in chunks); image=bytearray(end-base)
        for address,data in chunks: assert address>=base; image[address-base:address-base+len(data)]=data
        (folder/'image.bin').write_bytes(image)
        syms=map_symbols(map_path); (folder/'symbols.tsv').write_text(''.join(f"{s['address']:04x}\t{s['extent']}\t{s['name']}\t{'code' if s['code'] else 'data'}\n" for s in syms))
        pcs=collections.Counter(); versions=collections.defaultdict(set); stacks=[]; dynamic=collections.Counter(); unmatched=collections.Counter(); per_log={}
        for log in logs:
            local=collections.Counter(); local_sp=[]
            for line in log.read_text().splitlines():
                m=TRACE.match(line)
                if not m:continue
                pc=int(m[1],16); pcs[pc]+=1;local[pc]+=1;versions[pc].add(m[2].lower());stacks.append(int(m[3],16));local_sp.append(int(m[3],16))
                owner=next((s for s in reversed(syms) if s['code'] and s['address']<=pc<s['address']+s['extent']),None)
                if owner:dynamic[(owner['address'],owner['name'],owner['extent'])]+=1
                else:unmatched[pc]+=1
            per_log[log.name]={'instructions':sum(local.values()),'minimum_sp':min(local_sp) if local_sp else None}
        (folder/'pcs.tsv').write_text(''.join(f'{pc:04x}\t{count}\n' for pc,count in sorted(pcs.items())))
        patches=[]
        for pc,values in versions.items():
            expected=bytes(image[pc-base:pc-base+max(len(v)//2 for v in values)]).hex() if base<=pc<end else None
            if len(values)>1 or expected is not None and any(not expected.startswith(v) for v in values):patches.append({'pc':hex(pc),'trace_bytes':sorted(values),'image_bytes':expected})
        module={'decb_sha256':hashlib.sha256(raw).hexdigest(),'raw_sha256':hashlib.sha256(image).hexdigest(),'base':hex(base),'entry':hex(entry),'decb_entry':hex(exec_address),'loaded_records':[(hex(addr),len(data)) for addr,data in chunks],'trace_instructions':sum(pcs.values()),'minimum_sampled_sp':min(stacks) if stacks else None,'unmatched_pcs':{f'{pc:04x}':n for pc,n in unmatched.items()},'runtime_byte_mismatches':patches,'per_log':per_log}
        (folder/'hotspots.tsv').write_text('address\tmap_extent_bytes\tinstructions\tsymbol\n'+''.join(f'{addr:04x}\t{size}\t{count}\t{symbol}\n' for (addr,symbol,size),count in dynamic.most_common()))
        (folder/'trace-summary.json').write_text(json.dumps(module,indent=2)+'\n')
        project=folder/'project';project.mkdir(exist_ok=True)
        cmd=[str(a.ghidra/'support/analyzeHeadless'),str(project),'Brickstorm','-import',str(folder/'image.bin'),'-overwrite','-processor','6809:BE:16:default','-loader','BinaryLoader','-loader-baseAddr',hex(base),'-noanalysis','-scriptPath',str(ROOT/'tools/ghidra'),'-postScript','BrickstormAnalysis.java',str(folder)]
        module['command']=cmd
        env=dict(os.environ,JAVA_HOME='/usr/lib/jvm/java-25-openjdk-amd64',XDG_CONFIG_HOME=str(out/'ghidra-config'),XDG_CACHE_HOME=str(out/'ghidra-cache'))
        with (folder/'headless.log').open('w') as log: run=subprocess.run(cmd,env=env,stdout=log,stderr=subprocess.STDOUT)
        module['headless_exit']=run.returncode
        metadata['modules'][name]=module
        (out/'analysis.json').write_text(json.dumps(metadata,indent=2)+'\n')
        if run.returncode or not (folder/'listing.tsv').exists(): raise RuntimeError(f'Ghidra failed: {folder}/headless.log')
    print(out/'analysis.json')

if __name__=='__main__': main()
