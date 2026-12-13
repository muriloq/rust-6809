#!/usr/bin/env python3
"""Same fixed-width C kernels/vectors on SDCC 4.0 + original Z80Ex, calibrated T-states."""
import argparse,csv,hashlib,json,re,subprocess
from pathlib import Path
from benchmark import measured_vectors
from smoke import ROOT,command


def ihex(text):
    memory=bytearray(65536);loaded=set();end=False
    for line in text.splitlines():
        if not line.startswith(':'):raise ValueError('Intel HEX record')
        data=bytes.fromhex(line[1:])
        if sum(data)&255 or len(data)!=data[0]+5:raise ValueError('Intel HEX checksum/length')
        size=data[0];address=int.from_bytes(data[1:3],'big');kind=data[3]
        if kind==1:
            if size:raise ValueError('EOF length')
            end=True;continue
        if kind!=0 or end or address+size>65536:raise ValueError('unexpected HEX record/address')
        for i,value in enumerate(data[4:4+size]):
            if address+i in loaded:raise ValueError('overlapping records')
            memory[address+i]=value;loaded.add(address+i)
    if not end:raise ValueError('missing EOF')
    return memory,loaded


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'build/z80-benchmarks')
    parser.add_argument('--repeat',type=int,default=3)
    args=parser.parse_args()
    if args.repeat<1:parser.error('repeat must be positive')
    out=args.output.resolve()
    if out.exists():parser.error('refusing to overwrite evidence')
    out.mkdir(parents=True)
    prefix=ROOT/'.tools/z80/usr'
    runner=out/'runner'
    command(['cc','-O2','-I'+str(prefix/'include'),ROOT/'benchmarks/z80/runner.c',prefix/'lib/x86_64-linux-gnu/libz80ex.a','-o',runner],out/'build.log','RUNNER_ERROR')
    def execute(image,entry,inputs,expected):
        result=subprocess.run([str(runner),str(image),str(entry),*map(str,inputs),str(expected)],capture_output=True,text=True,timeout=30)
        record=json.loads(result.stdout);record['input']=inputs
        if result.returncode or record['status']!='PASS':raise RuntimeError(str(record))
        return record
    calibration=[]
    # Each interval includes the final RET, matching kernel-entry-to-return measurement.
    for name,raw,cycles in [('nop_ret','00c9',14),('call_ret_ret','cd0410c9c9',37),('indexed_store_ret','dd210080dd360155c9',43)]:
        image=out/(name+'.bin');memory=bytearray(65536);memory[0x1000:0x1000+len(raw)//2]=bytes.fromhex(raw);image.write_bytes(memory)
        record=execute(image,0x1000,[0,0,0],0)
        if record['tstates']!=cycles:raise RuntimeError('Z80 timing calibration mismatch')
        calibration.append(dict(name=name,**record))
    cases=[c for c in json.loads((ROOT/'tests/cases.json').read_text()) if 'kernels' in c.get('groups',[])]
    all_results=[];rows=[]
    for case in cases:
        for name,flags in [('default',[]),('speed',['--opt-code-speed']),('size',['--opt-code-size'])]:
            folder=out/case['id']/name;folder.mkdir(parents=True)
            source=ROOT/'benchmarks/cases'/(case['id']+'.c');ihx=folder/'kernel.ihx'
            command([prefix/'bin/sdcc','-mz80','--no-std-crt0','--code-loc','0x1000','--data-loc','0x8000',
                     '-I'+str(prefix/'share/sdcc/include'),'-L'+str(prefix/'share/sdcc/lib/z80'),*flags,source,'-o',ihx],folder/'build.log','COMPILE_FAIL')
            memory,loaded=ihex(ihx.read_text());image=folder/'kernel.bin';image.write_bytes(memory)
            maptext=(folder/'kernel.map').read_text()
            entry=int(re.search(r'^\s*([0-9A-F]{8})\s+_kernel_run\b',maptext,re.M)[1],16)
            # Every literal vector gates timing acceptance; operands enter the emulated stack at runtime.
            correctness=[execute(image,entry,v['input'],v['expected']) for v in case['vectors']]
            (folder/'correctness.json').write_text(json.dumps(correctness,indent=2)+'\n')
            measured=[]
            for vector in measured_vectors(case):
                repeats=[execute(image,entry,vector['input'],vector['expected']) for _ in range(args.repeat)]
                if len({v['tstates'] for v in repeats})!=1:raise RuntimeError('nondeterministic T-state count')
                measured.extend(repeats);r=repeats[0]
                rows.append(dict(kernel=case['id'],compiler='sdcc-z80',optimization=name,**dict(zip(['a','b','c'],vector['input'])),
                                 expected=vector['expected'],tstates=r['tstates'],repetitions=args.repeat,peak_stack_bytes=r['peak_stack_bytes'],
                                 linked_code_bytes=sum(a<0x8000 for a in loaded),initialized_ram_bytes=sum(a>=0x8000 for a in loaded)))
            record=dict(kernel=case['id'],optimization=name,status='PASS',correctness_vectors=len(correctness),timed_vectors=len(measured),measured=measured,
                        source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),binary_sha256=hashlib.sha256(image.read_bytes()).hexdigest())
            (folder/'result.json').write_text(json.dumps(record,indent=2)+'\n');all_results.append(record)
            print(case['id'],name,'PASS',flush=True)
    with (out/'results.csv').open('w') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    report=dict(status='PASS',cpu='original Z80',measurement='entry through RET, T-states; no wait states or interrupts',
                configurations=len(all_results),correctness_vectors=sum(r['correctness_vectors'] for r in all_results),
                timed_vectors=sum(r['timed_vectors'] for r in all_results),calibration=calibration,
                versions=json.loads((ROOT/'toolchain.lock.json').read_text())['z80_baseline'],
                source_hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [ROOT/'tools/benchmark_z80.py',ROOT/'benchmarks/z80/runner.c',ROOT/'tests/cases.json']},results=all_results)
    (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':main()
