#!/usr/bin/env python3
"""Verify and benchmark equivalent freestanding Rust, LLVM C, and CMOC kernels.

All inputs arrive after compilation. Timings use calibrated, interrupt-masked
6809 function entry-to-return intervals, including compiler-emitted helpers.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from bench_measure import calibrate,execute_kernel
from native_cc import driver
from coco import CoCo,MAILBOX,READY,RunnerError
from report_results import sections
from smoke import build_rom,command,symbols,validate_guards,validate_result

ROOT=Path(__file__).resolve().parents[1]
CLANG=driver('rom')
CMOC=ROOT/'.tools/cmoc/bin/cmoc'
LIBRARIES=ROOT/'build/sysroot/lib/rustlib/mc6809-unknown-none/lib'
PREFIX=bytes.fromhex('1a5010ce3d0086201f8b') # mask IRQ/FIRQ, S=$3D00, DP=$20


def cmoc_symbols(path):
    result={}
    for name,address in re.findall(r'^Symbol: (\S+) .* = ([0-9A-Fa-f]+)$',path.read_text(),re.M):
        result[name.lstrip('_')]=int(address,16)
    return result


def footprint(folder,compiler):
    if compiler!='cmoc':
        sec=sections(folder/'program.map')
        return dict(linked_rom_bytes=sec.get('.text',0)+sec.get('.data',0),
                    initialized_ram_bytes=sec.get('.data',0),zeroed_ram_bytes=sec.get('.bss',0),
                    direct_page_reserve_bytes=sec.get('.dp',0))
    counts={}
    for name,address,length in re.findall(r'^Section: (\S+) .* load at ([0-9A-F]+), length ([0-9A-F]+)$',(folder/'program.map').read_text(),re.M):
        counts[name]=counts.get(name,0)+int(length,16)
    return dict(linked_rom_bytes=(folder/'program.raw').stat().st_size+len(PREFIX),
                initialized_ram_bytes=counts.get('rwdata',0),zeroed_ram_bytes=counts.get('bss',0),direct_page_reserve_bytes=0)


def build(folder,compiler,level,case,empty=False):
    folder.mkdir(parents=True,exist_ok=True)
    log=folder/'build.log'
    manifest=dict(case=case['id'],compiler=compiler,opt=level,empty=empty,
                  overflow_checks='on' if compiler=='rust' else 'unsigned wrapping; signed operations bounded',
                  lto=False)
    (folder/'configuration.json').write_text(json.dumps(manifest,indent=2)+'\n')
    if compiler in ['rust','llvm-c']:
        if compiler=='rust':
            source=ROOT/'tests/cases'/f'{case["id"]}.rs'
            (folder/'case.rs').write_text(source.read_text() if not empty else '#[inline(never)]\n#[unsafe(export_name="kernel_run")]\npub extern "C" fn run(_:u16,_:u16,_:u16)->u32 {0}\n')
            shutil.copyfile(ROOT/'tests/adapters/target.rs',folder/'target.rs')
            command([ROOT/'build/rust/host/stage1/bin/rustc','-Zunstable-options','--edition=2024','--target',ROOT/'targets/mc6809-unknown-none.json','--sysroot',ROOT/'build/sysroot','-Cpanic=abort','-Copt-level='+level,'-Coverflow-checks=on','-Ccodegen-units=1','--emit=obj,asm,llvm-ir','--crate-name','regression',folder/'target.rs','--out-dir',folder],log,'COMPILE_FAIL',env=dict(os.environ,RUSTC_BOOTSTRAP='1'))
            probes=[ROOT/'benchmarks/markers.c']
        else:
            if empty:
                source=folder/'empty.c';source.write_text('#include "'+str(ROOT/'benchmarks/types.h')+'"\nu32 kernel_run(u16 a,u16 b,u16 c){(void)a;(void)b;(void)c;return 0;}\n')
            else:source=ROOT/'benchmarks/cases'/f'{case["id"]}.c'
            command([CLANG,'-mcpu=mc6809','-c','-x','c','/dev/null','-o',folder/'regression.o'],log,'COMPILE_FAIL')
            probes=[ROOT/'benchmarks/markers.c',source]
        build_rom(folder,level,str(CLANG),LIBRARIES,probes,ROOT/'benchmarks/transport.c',patched_c=True)
        labels=symbols(folder/'program.map')
    else:
        sources=[ROOT/'benchmarks/transport.c',ROOT/'benchmarks/markers.c']
        if empty:
            source=folder/'empty.c';source.write_text('#include "'+str(ROOT/'benchmarks/types.h')+'"\nu32 kernel_run(u16 a,u16 b,u16 c){(void)a;(void)b;(void)c;return 0;}\n')
        else:source=ROOT/'benchmarks/cases'/f'{case["id"]}.c'
        sources.append(source)
        flags=['--void-target','--raw','--org=C00A','--data=2100','--limit=FEFF','-O'+level,
               '--lwasm='+str(ROOT/'.sources/lwtools/lwasm/lwasm'),'--lwlink='+str(ROOT/'.sources/lwtools/lwlink/lwlink'),
               '--intdir='+str(folder),'-i']
        objects=[]
        for i,source in enumerate(sources):
            obj=folder/f'adapter-{i}.o'
            command([CMOC,*flags,'-c','-o',obj,source],log,'COMPILE_FAIL')
            objects.append(obj)
        command([CMOC,*flags,'-o',folder/'program.raw',*objects],log,'ASSEMBLE_OR_LINK_FAIL')
        raw=PREFIX+(folder/'program.raw').read_bytes()
        if len(raw)>0x3f00:raise RunnerError('CMOC cartridge overlaps CoCo I/O')
        (folder/'test.rom').write_bytes(raw.ljust(0x4000,b'\xff'))
        labels=cmoc_symbols(folder/'program.map')
        labels['_start']=0xc000
    for symbol in ['kernel_run','inputs_ready','results_ready']:
        if symbol not in labels:raise RunnerError(f'{compiler}: missing symbol {symbol}')
    (folder/'labels.json').write_text(json.dumps(labels,indent=2)+'\n')
    return labels,footprint(folder,compiler)


def correctness(folder,labels,vectors):
    records=[]
    expected_rom=(folder/'test.rom').read_bytes()[:0x3f00]
    with CoCo(folder/'test.rom',folder/'correctness.xroar.log','rom',pseudo_regs=True) as machine:
        remote=machine.remote
        for sequence,vector in enumerate(vectors,1):
            r=dict(input=vector['input'],expected=vector['expected'])
            try:
                if sequence>1:
                    remote.set_register('pc',0xc000)
                    remote.until(labels['inputs_ready'])
                elif int.from_bytes(remote.read(MAILBOX,2),'big')!=READY:remote.until(labels['inputs_ready'])
                remote.write(MAILBOX+2,sequence.to_bytes(2,'big')+b''.join(v.to_bytes(2,'big') for v in vector['input']))
                remote.until(labels['kernel_run'])
                before=remote.registers();return_pc=int.from_bytes(remote.read(before['s'],2),'big')
                remote.until(return_pc);after=remote.registers()
                if after['s']!=before['s']+2 or after['dp']!=before['dp']:raise RunnerError('kernel did not restore S/DP')
                if before['sam']&0x1800 or before['sam']!=after['sam']:raise RunnerError('SAM slow mode not preserved')
                remote.until(labels['results_ready'])
                memory=remote.read(MAILBOX,32)
                validate_guards(remote.read(0x3df0,16),memory[16:32])
                if remote.read(0x3500,16)!=b'\xa5'*16:raise RunnerError('stack guard overwritten')
                if remote.read(0xc000,0x3f00)!=expected_rom:raise RunnerError('ROM mapping changed')
                r['actual'],r['status']=validate_result(memory,sequence,vector['expected'])
                r['memory_hex']=memory.hex()
            except Exception as error:r.update(status='TIMEOUT' if isinstance(error,TimeoutError) else 'RUNNER_ERROR',detail=str(error))
            r['verified']=r['status']=='PASS'
            records.append(r)
            (folder/f'correctness-{sequence:03}.json').write_text(json.dumps(r,indent=2)+'\n')
    (folder/'correctness.json').write_text(json.dumps(records,indent=2)+'\n')
    return records


def measured_vectors(case):
    # Representative nontrivial workloads selected from the exact same literal
    # corpus, without recompilation or optimizer-visible constant arguments.
    wanted={
      'kernel_crc16':[[0,9,0],[0,256,1]],
      'kernel_insertion_sort':[[0x6809,16,0],[0x6809,16,2],[0x6809,16,3]],
      'kernel_sieve':[[224,0,0],[95,0,0]],
      'kernel_fixed_point':[[0x7fff,0x8000,(31<<3)|7],[0xff,0x7fff,(31<<3)|7]],
      'kernel_bytecode':[[0xff,1,63],[0x8000,0x7fff,63]],
    }[case['id']]
    return [next(v for v in case['vectors'] if v['input']==i) for i in wanted]


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'build/benchmarks')
    parser.add_argument('--jobs',type=int,default=3)
    parser.add_argument('--repeat',type=int,default=3)
    parser.add_argument('--compiler',action='append',choices=['rust','llvm-c','cmoc'])
    parser.add_argument('--case',action='append')
    args=parser.parse_args()
    if args.jobs<1 or args.repeat<1:parser.error('jobs and repeat must be positive')
    out=args.output.resolve()
    if out.exists():parser.error('refusing to overwrite benchmark evidence; choose --output')
    out.mkdir(parents=True)
    provenance=dict(toolchain_lock=json.loads((ROOT/'toolchain.lock.json').read_text()),
                    git_revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                    commands_in_per_configuration_logs=True,llvm_backend=dict(path=str(ROOT/'build/llvm/bin/llc'),library_sha256=hashlib.sha256((ROOT/'build/llvm/lib/libLLVM.so.24.0git').read_bytes()).hexdigest()),compilers={})
    for name,path in [('rust',ROOT/'build/rust/host/stage1/bin/rustc'),('llvm-c',CLANG),('cmoc',CMOC)]:
        if name in (args.compiler or ['rust','llvm-c','cmoc']):
            provenance['compilers'][name]=dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                version=subprocess.check_output([str(path),'--version'],text=True).strip())
    # HEAD alone does not identify an in-progress compiler/test increment.
    # Retain the exact source inputs before any compilation begins.
    provenance['sources']={}
    for directory in ['benchmarks','tests','tools','targets','runtime','patches']:
        for source in sorted((ROOT/directory).rglob('*')):
            if not source.is_file() or '__pycache__' in source.parts or source.suffix=='.pyc':continue
            relative=source.relative_to(ROOT)
            saved=out/'sources'/relative
            saved.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,saved)
            provenance['sources'][str(relative)]=hashlib.sha256(source.read_bytes()).hexdigest()
    for name,path in [('xroar',Path(os.environ.get('XROAR','~/xroar/bin/xroar')).expanduser()),
                      ('basic',Path(os.environ.get('COCO_ROMS','/home/muriloq/ebdt/web-emulators/coco'))/'bas13.rom'),
                      ('extended_basic',Path(os.environ.get('COCO_ROMS','/home/muriloq/ebdt/web-emulators/coco'))/'extbas11.rom')]:
        provenance[name]=dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (out/'provenance.json').write_text(json.dumps(provenance,indent=2)+'\n')
    cal=out/'calibration';cal.mkdir()
    (cal/'empty.c').write_text('')
    command([CLANG,'-c','-mcpu=mc6809',cal/'empty.c','-o',cal/'regression.o'],cal/'build.log','COMPILE_FAIL')
    build_rom(cal,'2',str(CLANG),LIBRARIES,[],ROOT/'benchmarks/calibration.S')
    calibration=calibrate(cal,symbols(cal/'program.map'))
    cases=[c for c in json.loads((ROOT/'tests/cases.json').read_text()) if 'kernels' in c.get('groups',[]) and (not args.case or c['id'] in args.case)]
    if args.case and set(args.case)-{c['id'] for c in cases}:parser.error('unknown kernel case')
    tasks=[(case,compiler,level) for case in cases for compiler in args.compiler or ['rust','llvm-c','cmoc'] for level in ['0','2']]
    def task(item):
        case,compiler,level=item
        folder=out/compiler/case['id']/('O'+level)
        result=dict(id=case['id'],compiler=compiler,optimization=level)
        try:
            labels,size=build(folder,compiler,level,case)
            result['footprint']=size
            correct=correctness(folder,labels,case['vectors'])
            result['correctness_vectors']=len(correct)
            if not all(v['verified'] for v in correct):raise RunnerError('kernel correctness gate failed; no timings accepted')
            empty_folder=folder/'empty';_,empty_size=build(empty_folder,compiler,level,case,True)
            result['empty_footprint']=empty_size
            size['incremental_linked_rom_bytes_including_helpers']=size['linked_rom_bytes']-empty_size['linked_rom_bytes']
            timed=measured_vectors(case)*args.repeat
            measured=execute_kernel(folder,labels,timed)
            if not all(v['verified'] for v in measured):raise RunnerError('timed execution failed')
            for vector in measured_vectors(case):
                repeats=[v for v in measured if v['input']==vector['input']]
                if len({v['cycles'] for v in repeats})!=1:raise RunnerError('timing differs across interrupt-masked repetitions')
                if len({v['peak_stack_bytes_including_return'] for v in repeats})!=1:raise RunnerError('stack peak differs across repetitions')
            for v in measured:
                v['peak_total_stack_during_kernel_bytes']=0x3d00-v['minimum_sp']
            result.update(status='PASS',measured=measured)
        except Exception as error:
            result.update(status='FAIL',detail=str(error))
        folder.mkdir(parents=True,exist_ok=True)
        (folder/'result.json').write_text(json.dumps(result,indent=2)+'\n')
        print(compiler,case['id'],'O'+level,result['status'],result.get('detail',''),flush=True)
        return result
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:results=list(pool.map(task,tasks))
    report=dict(status='PASS' if results and all(r['status']=='PASS' for r in results) else 'FAIL',
                calibration=calibration,interval=calibration['interval'],repeat=args.repeat,results=results)
    (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    return 0 if report['status']=='PASS' else 1


if __name__=='__main__':sys.exit(main())
