#!/usr/bin/env python3
"""Binary128 full-bit/flag regressions: exact oracle, independent GCC, Rust, CoCo.

The checked-in vectors are the primary oracle. Random host comparisons also use
an exact integer oracle and a separately linked GCC/libgcc binary128 reference.
Target tests reuse the cartridge pipeline and group at most 32 runtime inputs;
each call's entire 128-bit result is checked, with standalone exception flags.
"""
import argparse
import concurrent.futures
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

from build_f128 import build as build_runtime
from coco import CoCo,RunnerError,TrapError
from native_cc import compile_c,driver
from smoke import build_rom,command,symbols,StageFailure

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'tests/f128'
sys.path.insert(0,str(SOURCE))
from corpus import random_pairs
from oracle import calculate
from oracle import INF,FRAC,NAN

OPS=['add','sub','mul','div']
U8=ctypes.c_uint8
POINTER=ctypes.POINTER(U8)


def failure_status(error):
    if isinstance(error,StageFailure):return error.status
    if isinstance(error,TrapError):return 'PANIC_OR_TRAP'
    if isinstance(error,(TimeoutError,subprocess.TimeoutExpired)):return 'TIMEOUT'
    if isinstance(error,AssertionError) and str(error)=='binary128 result/flags mismatch':return 'WRONG_RESULT'
    if isinstance(error,subprocess.CalledProcessError):return 'COMPILE_FAIL'
    return 'RUNNER_ERROR'


def load_vectors():
    rows=[json.loads(line) for line in (SOURCE/'vectors.jsonl').read_text().splitlines()]
    if len({r['id'] for r in rows})!=len(rows):raise ValueError('duplicate stable vector ID')
    for r in rows:
        bits,flags=calculate(r['op'],int(r['a'],16),int(r['b'],16),r['rounding'])
        if (f'{bits:032x}',flags)!=(r['result'],r['flags']):raise ValueError('oracle/literal mismatch: '+r['id'])
    return rows


def function(path,name,reference=False):
    library=ctypes.CDLL(str(path));fn=getattr(library,name)
    fn.argtypes=[POINTER,POINTER,POINTER,*([U8,U8] if reference else [U8])]
    fn.restype=U8
    fn._library=library
    return fn


def invoke(fn,a,b,mode,op=None):
    # Guard both inputs and output, then verify all 16 result bytes.
    aa=(U8*32)(*([0xa5]*8+list(bytes.fromhex(a))+[0x5a]*8))
    bb=(U8*32)(*([0xa5]*8+list(bytes.fromhex(b))+[0x5a]*8))
    zz=(U8*32)(*([0xc3]*8+[0xcc]*16+[0x3c]*8))
    ptr=lambda x:ctypes.cast(ctypes.byref(x,8),POINTER)
    flags=fn(ptr(zz),ptr(aa),ptr(bb),*([op,mode] if op is not None else [mode]))
    if bytes(aa[8:24]).hex()!=a or bytes(bb[8:24]).hex()!=b:raise AssertionError('input modified')
    for buf,left,right in [(aa,0xa5,0x5a),(bb,0xa5,0x5a),(zz,0xc3,0x3c)]:
        if bytes(buf[:8])!=bytes([left])*8 or bytes(buf[24:])!=bytes([right])*8:raise AssertionError('buffer canary modified')
    return bytes(zz[8:24]).hex(),int(flags)


def host_tests(out,rows,random_count,jobs):
    out.mkdir(parents=True)
    commands=[]
    def cc(command):
        commands.append(list(map(str,command)))
        subprocess.run(list(map(str,command)),check=True)
    cc(['cc','-O2','-fPIC','-frounding-math','-ftrapping-math','-fno-ipa-pure-const','-c',SOURCE/'reference_ops.c','-o',out/'reference_ops.o'])
    cc(['cc','-O2','-fPIC','-frounding-math','-c',SOURCE/'reference.c','-o',out/'reference.o'])
    cc(['cc','-shared','-Wl,-Bsymbolic','-static-libgcc',out/'reference.o',out/'reference_ops.o','-lm','-o',out/'libreference.so'])
    ref=function(out/'libreference.so','reference_f128',True)
    implementations={}
    for opt in ['0','2']:
        for sanitize in [False,True]:
            archive=build_runtime('host',opt,jobs,sanitize)
            name=f'softfloat-O{opt}'+('-ubsan' if sanitize else '')
            implementations[name]={op:function(archive.parent/'libcoco_f128.so','coco_f128_'+op) for op in OPS}
    rust={}
    for opt in ['0','2']:
        for op in OPS:
            folder=out/'rust'/op/('O'+opt);folder.mkdir(parents=True)
            command([ROOT/'.tools/bootstrap/bin/rustc','--edition=2024','--crate-type=cdylib','--cfg','quad_'+op,
                     '-Cpanic=abort','-Copt-level='+opt,'--emit=link,asm,llvm-ir','--crate-name','native_f128',SOURCE/'native.rs','--out-dir',folder],
                    folder/'build.log','COMPILE_FAIL',env=dict(os.environ,RUSTC_BOOTSTRAP='1'))
            rust[op,opt]=function(folder/'libnative_f128.so','quad_operation')
    (out/'commands.json').write_text(json.dumps(commands,indent=2)+'\n')
    counts=dict(literal_vectors=0,portable_comparisons=0,gcc_comparisons=0,rust_comparisons=0,random_vectors=0,rust_nan_policy_variations=0)
    def check(row,include_rust=False):
        expected=(row['result'],row['flags'])
        observed={}
        try:
            reference=invoke(ref,row['a'],row['b'],row['rounding'],OPS.index(row['op']))
            observed['gcc']=reference
            if reference!=expected:raise AssertionError('independent GCC result/flags differ')
            counts['gcc_comparisons']+=1
            for name,ops in implementations.items():
                actual=invoke(ops[row['op']],row['a'],row['b'],row['rounding'])
                observed[name]=actual
                if actual!=expected:raise AssertionError(name+' result/flags differ')
                counts['portable_comparisons']+=1
            if include_rust and row['rounding']==0:
                for opt in ['0','2']:
                    actual=invoke(rust[row['op'],opt],row['a'],row['b'],0)
                    observed['rust-O'+opt]=actual
                    expected_bits=int(row['result'],16);actual_bits=int(actual[0],16)
                    if (expected_bits&INF)==INF and expected_bits&FRAC:
                        # Rust permits arithmetic NaN signs/payloads to vary.
                        # Preserve the raw result and require a quiet NaN;
                        # the standalone port remains bit-exact canonical.
                        if (actual_bits&INF)!=INF or not actual_bits&(1<<111) or actual[1]!=0:
                            raise AssertionError('native Rust did not produce a quiet NaN')
                        if actual[0]!=row['result']:
                            counts['rust_nan_policy_variations']+=1
                            with (out/'rust-nan-policy.jsonl').open('a') as stream:
                                stream.write(json.dumps(dict(id=row['id'],optimization=opt,raw=actual[0],canonical=row['result']))+'\n')
                    elif actual!=(row['result'],0):raise AssertionError('native Rust result differs')
                    counts['rust_comparisons']+=1
        except Exception as error:
            (out/'failure.json').write_text(json.dumps(dict(vector=row,expected=expected,observed=observed,detail=str(error)),indent=2)+'\n')
            raise
    for row in rows:
        check(row,True);counts['literal_vectors']+=1
    for index,(a,b) in enumerate(random_pairs(random_count)):
        for op in OPS:
            for mode in range(4):
                result,flags=calculate(op,a,b,mode)
                row=dict(id=f'seed-1286809/{index}/{op}/r{mode}',op=op,a=f'{a:032x}',b=f'{b:032x}',rounding=mode,result=f'{result:032x}',flags=flags)
                check(row);counts['random_vectors']+=1
        if index%1024==0:
            (out/'progress.json').write_text(json.dumps(dict(random_pairs=index+1,**counts),indent=2)+'\n')
    # Explicitly verify output aliasing and unsupported-mode behavior.
    aliases=0;state_checks=0;state_rows=load_vectors()
    for implementation,ops in implementations.items():
        for op,fn in ops.items():
            state=[U8.in_dll(fn._library,name) for name in ['softfloat_roundingMode','softfloat_detectTininess','softfloat_exceptionFlags']]
            saved=[field.value for field in state]
            try:
                for mode in range(4):
                    for field,value in zip(state,[3,0,0x15]):field.value=value
                    row=next(r for r in state_rows if r['op']==op and r['rounding']==mode and r['flags'])
                    assert invoke(fn,row['a'],row['b'],mode)==(row['result'],row['flags'])
                    assert [field.value for field in state]==[3,0,0x15],'SoftFloat state leaked across call'
                    state_checks+=1
            finally:
                for field,value in zip(state,saved):field.value=value
            for offset in [0,4,16]:
                buf=(U8*64)(*([0xa5]*64));a=(0x3fff<<112)+1;b=(0x4000<<112)+1
                buf[8:24]=a.to_bytes(16,'big');buf[32:48]=b.to_bytes(16,'big')
                output=ctypes.cast(ctypes.byref(buf,8+offset),POINTER)
                before=bytes(buf)
                flags=fn(output,ctypes.cast(ctypes.byref(buf,8),POINTER),ctypes.cast(ctypes.byref(buf,32),POINTER),0)
                expected=calculate(op,a,b)
                assert(bytes(buf[8+offset:24+offset]).hex(),flags)==(f'{expected[0]:032x}',expected[1])
                wanted=bytearray(before);wanted[8+offset:24+offset]=expected[0].to_bytes(16,'big')
                assert bytes(buf)==bytes(wanted),'write outside aliased output span'
                aliases+=1
            untouched=(U8*16)(*([0xcc]*16))
            assert fn(untouched,None,None,4)==0x80 and bytes(untouched)==b'\xcc'*16
    report=dict(status='PASS',**counts,alias_checks=aliases,state_preservation_checks=state_checks,seed='0x1286809',random_pairs=random_count,
                python=platform.python_version(),native_rust_flags_observed=False,
                policy='IEEE binary128; nearest/zero/down/up; tininess after rounding; canonical NaNs')
    (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print('HOST PASS',json.dumps(counts),flush=True)
    return report


def target_test(out,op,kind,opt,rows,runtime_objects,negative=False):
    folder=out/op/kind/('O'+opt);folder.mkdir(parents=True)
    vectors=[r for r in rows if r['op']==op and (kind=='standalone' or r['rounding']==0)]
    log=folder/'build.log';log.write_text('')
    clang=str(driver('rom'))
    result=dict(op=op,path=kind,optimization=opt,runtime_optimization='2',expected_vectors=len(vectors),vectors=[])
    try:
        compile_c(clang,SOURCE/'transport.c',folder/'transport.o',opt,log,extra_flags=['-DQUAD_NEGATIVE=1'] if negative else [])
        if kind=='standalone':
            compile_c(clang,SOURCE/'standalone.c',folder/'regression.o',opt,log,extra_flags=['-DQUAD_OP='+op])
        else:
            command([ROOT/'build/rust/host/stage1/bin/rustc','-Zunstable-options','--edition=2024','--target',ROOT/'targets/mc6809-unknown-none.json',
                     '--sysroot',ROOT/'build/sysroot','-Cpanic=abort','-Copt-level='+opt,'-Coverflow-checks=on','--cfg','quad_'+op,
                     '--emit=obj,asm,llvm-ir','--crate-name','regression',SOURCE/'native.rs','--out-dir',folder],log,'COMPILE_FAIL',env=dict(os.environ,RUSTC_BOOTSTRAP='1'))
            ir=(folder/'regression.ll').read_text();asm=(folder/'regression.s').read_text()
            opcode=dict(add='fadd',sub='fsub',mul='fmul',div='fdiv')[op]
            if opcode+' fp128' not in ir or '__rust6809_f128_'+op not in asm:raise AssertionError('native binary128 operation/helper was eliminated')
        (folder/'empty.c').write_text('')
        build_rom(folder,opt,clang,ROOT/'build/sysroot/lib/rustlib/mc6809-unknown-none/lib',
                  [folder/'transport.o',*runtime_objects],folder/'empty.c',patched_c=True)
        labels=symbols(folder/'program.map')
        expected_rom=(folder/'test.rom').read_bytes()[:0x3f00]
        (folder/'vectors.jsonl').write_text(''.join(json.dumps(v)+'\n' for v in vectors))
        with CoCo(folder/'test.rom',folder/'xroar.log','rom') as machine:
            remote=machine.remote
            for trap in ['native_trap','quad_panic']:
                if trap in labels:remote.breakpoint(labels[trap])
            batch_base=labels['quad_batch'];mul_count=0
            for batch_number,start in enumerate(range(0,len(vectors),32),1):
                batch=vectors[start:start+32]
                result['active_batch']=batch_number
                if batch_number>1:remote.set_register('pc',labels['_start'])
                if batch_number>1 or int.from_bytes(remote.read(0x3e00,2),'big')!=0x6809:remote.until(labels['inputs_ready'])
                payload=b''.join(bytes.fromhex(v['a']+v['b'])+bytes([v['rounding']]) for v in batch)
                padded=payload+b'\xee'*(1056-len(payload))
                for offset in range(0,len(padded),256):remote.write(batch_base+16+offset,padded[offset:offset+256])
                remote.write(0x3e04,len(batch).to_bytes(2,'big'))
                trace=op=='mul' and any(v['id']=='mul/nextone-nextone/r0' for v in batch)
                if trace:remote.command('qRcmd,'+b'trace 1'.hex())
                remote.write(0x3e02,batch_number.to_bytes(2,'big'))
                try:remote.until(labels['results_ready'])
                except Exception as error:
                    try:
                        memory=remote.read(0x3e00,32);index=int.from_bytes(memory[6:8],'big')
                        crash=dict(registers=remote.registers(),mailbox=memory.hex(),batch=batch_number,
                                   active_vector=batch[index] if index<len(batch) else None)
                        (folder/'crash.json').write_text(json.dumps(crash,indent=2)+'\n')
                        (folder/'crash-batch.bin').write_bytes(remote.read(batch_base,1648))
                        if memory[:2] in [b'\xde\xad',b'\xba\xd0']:
                            raise StageFailure('PANIC_OR_TRAP','binary128 arithmetic reached a panic/native trap') from error
                    except StageFailure:raise
                    except Exception:pass
                    raise
                finally:
                    if trace:remote.command('qRcmd,'+b'trace 0'.hex())
                memory=remote.read(0x3e00,0xb0)
                if memory[:2]!=b'\x60\x0d' or int.from_bytes(memory[10:12],'big')!=batch_number:raise RunnerError('completion/vector ID mismatch')
                raw=remote.read(batch_base,1648)
                (folder/f'batch-{batch_number:03}.bin').write_bytes(raw)
                if raw[:16]!=b'\xa5'*16 or raw[1072:1088]!=b'\xc3'*16 or raw[1632:]!=b'\x3c'*16:raise RunnerError('batch storage canary overwritten')
                if raw[16:1072]!=padded:raise RunnerError('runtime input storage modified')
                if raw[1088+len(batch)*17:1632]!=b'\xcc'*(544-len(batch)*17):raise RunnerError('unused output storage modified')
                if remote.read(0x3df0,16)!=b'\xa5'*16 or memory[16:32]!=b'\x5a'*16:raise RunnerError('mailbox guard overwritten')
                remote.until(labels['rom_complete']);regs=remote.registers()
                if regs['s']!=0x3d00 or regs['dp']!=0x20 or remote.read(0x3500,16)!=b'\xa5'*16:raise RunnerError('stack/DP restoration or stack guard failed')
                for index,vector in enumerate(batch):
                    output=raw[1088+index*17:1088+(index+1)*17]
                    actual=output[:16].hex();flags=output[16]
                    status='PASS' if actual==vector['result'] and flags==(vector['flags'] if kind=='standalone' else 0) else 'WRONG_RESULT'
                    record=dict(id=vector['id'],expected=vector['result'],actual=actual,expected_flags=vector['flags'] if kind=='standalone' else None,
                                actual_flags=flags,status=status,verified=status=='PASS',batch=batch_number)
                    result['vectors'].append(record)
                if any(v['status']!='PASS' for v in result['vectors']):raise AssertionError('binary128 result/flags mismatch')
            if remote.read(0xc000,0x3f00)!=expected_rom:raise RunnerError('ROM mapping/content changed')
        if op=='mul':
            mul_count=len(re.findall(r'^[0-9a-f]{4}\|[^\n]*\bMUL\b',(folder/'xroar.log').read_text(),re.M))
            if not mul_count:raise AssertionError('hardware MUL was not executed')
        result.update(status='PASS',verified_vectors=len(result['vectors']),hardware_mul_trace_instructions=mul_count)
    except Exception as error:
        result.update(status=failure_status(error),detail=str(error),verified_vectors=sum(v['verified'] for v in result['vectors']))
    (folder/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print('TARGET',op,kind,'O'+opt,result['status'],result.get('detail',''),flush=True)
    return result


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'build/f128-results')
    parser.add_argument('--random-pairs',type=int,default=100000)
    parser.add_argument('--jobs',type=int,default=4)
    parser.add_argument('--host-only',action='store_true')
    parser.add_argument('--target-only',action='store_true')
    parser.add_argument('--limit',type=int,help='bring-up only: first N vectors per operation/mode, plus the MUL trace probe')
    args=parser.parse_args()
    if args.jobs<1 or args.random_pairs<0 or (args.limit is not None and args.limit<1):parser.error('invalid count')
    if args.host_only and args.target_only:parser.error('choose host-only or target-only')
    out=args.output.resolve()
    if out.exists():parser.error('refusing to overwrite evidence; choose --output')
    out.mkdir(parents=True)
    rows=load_vectors()
    if args.limit:
        selected=[];counts={}
        for row in rows:
            key=row['op'],row['rounding'];counts[key]=counts.get(key,0)+1
            if counts[key]<=args.limit:selected.append(row)
        probe=next(r for r in rows if r['id']=='mul/nextone-nextone/r0')
        if probe not in selected:selected.append(probe)
        rows=selected
    provenance=dict(git_revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                    llvm_sha256=hashlib.sha256((ROOT/'build/llvm/lib/libLLVM.so.24.0git').read_bytes()).hexdigest(),
                    toolchain_lock=json.loads((ROOT/'toolchain.lock.json').read_text()),limited=bool(args.limit),
                    sources={})
    for directory in ['tests/f128','runtime/softfloat']:
        for path in sorted((ROOT/directory).rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts:
                provenance['sources'][str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
    for name in ['runtime/f128.c','runtime/f128.h','tools/test_f128.py','tools/f128_llvm.py','patches/llvm-mc6809-rust.patch']:
        provenance['sources'][name]=hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
    (out/'provenance.json').write_text(json.dumps(provenance,indent=2)+'\n')
    report={}
    if not args.target_only:
        try:report['host']=host_tests(out/'host',rows,args.random_pairs,args.jobs)
        except Exception as error:
            status='WRONG_RESULT' if isinstance(error,AssertionError) else failure_status(error)
            report.update(host=dict(status=status,detail=str(error)),status='FAIL',limited=bool(args.limit))
            (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
            return 1
    if not args.host_only:
        archive=build_runtime('rom','2',args.jobs)
        objects=list(archive.parent.glob('*.o'))
        tasks=[(op,kind,opt) for op in OPS for kind in ['standalone','native'] for opt in ['0','2']]
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            report['target']=list(pool.map(lambda t:target_test(out/'rom',*t,rows,objects),tasks))
        control=target_test(out/'negative-control','mul','standalone','2',rows[:32],objects,negative=True)
        wrong=[v for v in control['vectors'] if v['status']=='WRONG_RESULT']
        report['negative_control']=dict(status='PASS' if wrong and control.get('detail')=='binary128 result/flags mismatch' else 'FAIL',
                                        deliberately_corrupted_byte='least significant result byte',detected_vectors=len(wrong))
    report['status']='PASS' if all(r['status']=='PASS' for r in report.get('target',[])) else 'FAIL'
    if report.get('negative_control',{}).get('status','PASS')!='PASS':report['status']='FAIL'
    report['limited']=bool(args.limit)
    (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    return 0 if report['status']=='PASS' else 1


if __name__=='__main__':raise SystemExit(main())
