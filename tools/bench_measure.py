"""Cycle/stack measurement using pinned XRoar, calibrated at fixed SAM slow rate.

XRoar monitor cycles is a 32-bit master-event counter. In CoCo 1/2 SAM slow
mode every CPU bus/internal cycle advances it by 16. A mandatory instruction
calibration establishes this conversion before benchmark results are accepted.
"""
import hashlib
import json
from pathlib import Path
import re

from coco import CoCo, RunnerError, MAILBOX, READY
from smoke import validate_guards, validate_result

MASTER_HZ=14318180
TICKS_PER_CYCLE=16


def monitor(remote, command):
    reply=remote.command('qRcmd,'+command.encode().hex())
    if reply=='OK':return ''
    try:return bytes.fromhex(reply).decode().strip()
    except (ValueError,UnicodeDecodeError) as error:raise RunnerError('invalid monitor response: '+reply) from error


def ticks(remote):
    text=monitor(remote,'cycles')
    match=re.fullmatch(r'(\d+) cycles',text)
    if not match:raise RunnerError('invalid XRoar counter: '+text)
    return int(match[1])


def delta_cycles(start,end):
    delta=(end-start)&0xffffffff
    if delta%TICKS_PER_CYCLE:raise RunnerError(f'counter delta {delta} is not an integral slow CPU cycle')
    return delta//TICKS_PER_CYCLE


def audio_pia_state(remote):
    """Snapshot DAC controls, latch and DDR while the CPU is debugger-stopped."""
    controls=[remote.read(address,1)[0]&63 for address in (0xff01,0xff03,0xff21,0xff23)]
    control=controls[2]
    remote.write(0xff21,bytes([control|4]));value=remote.read(0xff20,1)[0]
    remote.write(0xff21,bytes([control&~4]));direction=remote.read(0xff20,1)[0]
    remote.write(0xff21,bytes([control]))
    return controls+[value,direction]


def measured_call(remote, entry):
    remote.until(entry)
    before=remote.registers()
    if before.get('sam',0x1800)&0x1800:
        raise RunnerError('SAM was not verified in fixed slow mode')
    if before['cc']&0x50 != 0x50:
        raise RunnerError('interrupts are not masked during measurement')
    return_pc=int.from_bytes(remote.read(before['s'],2),'big')
    start=ticks(remote)
    if ticks(remote)!=start:raise RunnerError('CPU clock advanced while debugger was stopped')
    monitor(remote,'trace 1')
    try:remote.until(return_pc)
    finally:monitor(remote,'trace 0')
    end=ticks(remote)
    if ticks(remote)!=end:raise RunnerError('CPU clock advanced after return breakpoint')
    after=remote.registers()
    if after.get('sam')!=before['sam']:
        raise RunnerError('kernel changed SAM configuration during measurement')
    if after['s']!=before['s']+2 or after['dp']!=before['dp']:
        raise RunnerError('kernel stack/direct-page restoration failed')
    return dict(start_ticks=start,end_ticks=end,cycles=delta_cycles(start,end),
                entry_registers=before,return_registers=after,return_pc=return_pc,
                entry_sp=before['s'],caller_sp=before['s']+2)


def trace_stack(text,caller_sp,entry_sp):
    values=[int(v,16) for v in re.findall(r'^[0-9a-f]{4}\|[^\n]*\bs=([0-9a-f]{4})\b',text,re.M)]
    if not values:raise RunnerError('XRoar produced no register trace; peak stack is unverified')
    minimum=min([entry_sp,*values])
    if minimum<0x3510 or max(values)>0x3d00:
        raise RunnerError('kernel exceeded cartridge stack budget')
    return dict(trace_instructions=len(values),minimum_sp=minimum,
                peak_stack_bytes_including_return=caller_sp-minimum)


def calibrate(folder,labels):
    folder=Path(folder)
    records=[]
    for name,expected in [('clock_nop1',7),('clock_nop10',25),('clock_loop',77),('stack_depth',None)]:
        log=folder/(name+'.xroar.log')
        with CoCo(folder/'test.rom',log,'rom',pseudo_regs=True) as machine:
            if int.from_bytes(machine.remote.read(MAILBOX,2),'big')!=READY:
                machine.remote.until(labels['calibration_ready'])
            machine.remote.write(MAILBOX+2,b'\0\1')
            # Earlier calls in main are untraced; only the named leaf is timed.
            result=measured_call(machine.remote,labels[name])
            if expected is not None and result['cycles']!=expected:
                raise RunnerError(f'{name}: {result["cycles"]} cycles, expected {expected}')
            machine.remote.until(labels['rom_complete'])
        result.update(name=name,expected_cycles=expected,**trace_stack(log.read_text(),result['caller_sp'],result['entry_sp']))
        if name=='stack_depth' and result['peak_stack_bytes_including_return']!=135:
            raise RunnerError('known 135-byte stack control did not match trace')
        records.append(result)
    report=dict(status='PASS',master_hz=MASTER_HZ,ticks_per_cpu_cycle=TICKS_PER_CYCLE,
                cpu_hz=MASTER_HZ/TICKS_PER_CYCLE,mode='CoCo 1/2 MC6809 SAM R=0, interrupts masked',
                interval='function entry through return, excludes caller argument setup and call instruction',records=records)
    (folder/'calibration.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def execute_kernel(folder,labels,vectors):
    folder=Path(folder)
    results=[]
    expected_rom=(folder/'test.rom').read_bytes()[:0x3f00]
    # One machine per vector for timed runs, avoiding cross-vector cache/state.
    # Pure 6809 has no instruction/data cache. Initialization is outside timing.
    for sequence,vector in enumerate(vectors,1):
        prefix=folder/f'vector-{sequence:03}'
        record=dict(input=vector['input'],expected=vector['expected'])
        try:
            with CoCo(folder/'test.rom',prefix.with_suffix('.xroar.log'),'rom',pseudo_regs=True) as machine:
                remote=machine.remote
                if int.from_bytes(remote.read(MAILBOX,2),'big')!=READY:remote.until(labels['inputs_ready'])
                remote.write(MAILBOX+2,sequence.to_bytes(2,'big')+b''.join(v.to_bytes(2,'big') for v in vector['input']))
                record.update(measured_call(remote,labels['kernel_run']))
                remote.until(labels['results_ready'])
                memory=remote.read(MAILBOX,32)
                prefix.with_suffix('.memory.bin').write_bytes(memory)
                validate_guards(remote.read(0x3df0,16),memory[16:32])
                if remote.read(0x3500,16)!=b'\xa5'*16:raise RunnerError('stack guard overwritten')
                if remote.read(0xc000,0x3f00)!=expected_rom:raise RunnerError('ROM mapping/content changed')
                record['actual'],record['status']=validate_result(memory,sequence,vector['expected'])
                record['result_canaries']=True
            record.update(trace_stack(prefix.with_suffix('.xroar.log').read_text(),record['caller_sp'],record['entry_sp']))
            record['microseconds']=record['cycles']*TICKS_PER_CYCLE*1e6/MASTER_HZ
        except Exception as error:
            record.update(status='TIMEOUT' if isinstance(error,TimeoutError) else 'RUNNER_ERROR',detail=str(error))
        record['verified']=record['status']=='PASS'
        prefix.with_suffix('.json').write_text(json.dumps(record,indent=2)+'\n')
        results.append(record)
    return results
