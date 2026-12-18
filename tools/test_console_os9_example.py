#!/usr/bin/env python3
"""Check an unchanged PMODE 4 viewer on a dedicated OS-9 L2 VDG boot disk."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from bench_measure import monitor
from coco import RunnerError
from smoke import ROOT, symbols
from test_console_example import verify_bitmap_text
from test_product_entries import os9_product


def stop_user(remote, base, module, address):
    # Kernel/user code may share a logical address in different MMU tasks.
    for _ in range(256):
        remote.until(address)
        if remote.registers()['init']&1 and remote.read(base,20)==module[:20]:return
        remote.command('s')
    raise RunnerError('unexpected OS-9 module placement')


def check_bridge_errors(package, output, boot_disk):
    """Fault injection at the real I$Write return; child modules stay unchanged."""
    package=Path(package).resolve();output=Path(output).resolve()
    os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
    module=(package/'test.os9').read_bytes();labels=symbols(package/'program.map')
    base=65536-((len(module)+8191)//8192)*8192
    entry=base+13+labels['coco_console_os9_graphics'];rows=[]
    for name,carry,error,written,expected in [('lost-error',1,0,2,245),
            ('short-write',0,0,2,245),('preserved-error',1,237,2,237)]:
        folder=output/name;folder.mkdir(parents=True,exist_ok=True)
        def inject(remote):
            stop_user(remote,base,module,entry);regs=remote.registers()
            returned=int.from_bytes(remote.read(regs['s'],2),'big')
            code=remote.read(entry,64);swi=entry+code.index(bytes.fromhex('103f8a'))
            stop_user(remote,base,module,swi+3)
            actual=remote.registers()
            if actual['cc']&1 or actual['y']!=3:raise RunnerError('real graphics write did not succeed before injection')
            remote.set_register('cc',(actual['cc']&~1)|carry)
            remote.set_register('b',error);remote.set_register('y',written)
            stop_user(remote,base,module,returned)
            if remote.registers()['x']!=expected:raise RunnerError('graphics bridge lost the injected failure')
        result=os9_product(folder,package,expected=1,boot_disk=Path(boot_disk).resolve(),
            redirect_stdin='/term',keyboard_driver=inject)
        rows.append(dict(case=name,carry=carry,os_error=error,written=written,
            bridge_error=expected,**result))
    (output/'result.json').write_text(json.dumps(dict(status='PASS',fault_injection=True,results=rows),indent=2)+'\n')
    return rows


def check(package, output, boot_disk, columns=42):
    package=Path(package).resolve();output=Path(output).resolve()
    output.mkdir(parents=True,exist_ok=True)
    os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
    module=(package/'test.os9').read_bytes();labels=symbols(package/'program.map')
    # OS-9 places the module at the top of the process DAT, in whole 8 KiB
    # blocks. Verify its loaded header at every stop before trusting offsets.
    base=65536-((len(module)+8191)//8192)*8192
    entry=base+13  # Native module header precedes linker addresses.
    evidence={}
    def stage(name):
        (output/'stage.txt').write_text(name+'\n')
    def keyboard(remote):
        def stop(address):
            stop_user(remote,base,module,address)
        # Observe the real SS.DStat output packet; never inject an address or
        # alter a guest register to manufacture a successful display mapping.
        stat=entry+labels['coco_console_os9_stat']
        for _ in range(16):
            stop(stat);regs=remote.registers();packet=regs['x']
            query=remote.read(packet,8)
            if query[1:3]==b'\x00\x12':
                returned=int.from_bytes(remote.read(regs['s'],2),'big')
                stop(returned)
                if remote.registers()['x']!=0:raise RunnerError('SS.DStat failed')
                address=int.from_bytes(remote.read(packet+4,2),'big')
                break
        else:raise RunnerError('graphics status query missing')
        if not address or address+6144>65536:raise RunnerError('invalid graphics mapping')
        stage('waiting for keyboard after initial drawing')
        poll=entry+labels['coco_os9_ready'];stop(poll)
        def prefix():return remote.read(address,1)[0]&(255 if columns==32 else 248 if columns==51 else 252)
        normal=64 if columns==32 else 128;panned=4 if columns==32 else 8
        if prefix()!=normal:raise RunnerError('viewer heading missing')
        verify_bitmap_text(remote.read(address,6144),columns)
        stage('initial pixels verified')
        def next_poll(release=False):
            regs=remote.registers();returned=int.from_bytes(remote.read(regs['s'],2),'big')
            stop(returned)
            # OS-9 scans/repeats keys in IRQs while the application redraws.
            # Release after SS.Ready acknowledges input, before a long redraw
            # can queue repeated panning keys. Do not consume or inject bytes.
            if release and remote.registers()['x']==1:
                if monitor(remote,'input reset'):raise RunnerError('key release failed')
            stop(poll)
        def key(character, expected):
            stage('panning '+character)
            if monitor(remote,f'input key {ord(character)} 1'):raise RunnerError('key press failed')
            for _ in range(128):
                next_poll(release=True)
                if prefix()==expected:break
            else:raise RunnerError('OS-9 panning key did not update the heading')
            if monitor(remote,'input reset'):raise RunnerError('key release failed')
            for _ in range(3):next_poll()
        key('L',panned);key('H',normal)
        verify_bitmap_text(remote.read(address,6144),columns)
        stage('panned pixels verified; quitting')
        evidence.update(graphics_address=address,ptbr_styles_verified=True,pan_right=True,pan_left=True)
        if monitor(remote,'input key 81 1'):raise RunnerError('quit key failed')
    result=os9_product(output,package,expected=0,boot_disk=Path(boot_disk).resolve(),
        redirect_stdin='/term',keyboard_driver=keyboard,simulated_seconds=2400,wall_seconds=60)
    result.update(status='PASS',verified=True,columns=columns,bitmap=True,**evidence,
        artifact_sha256=hashlib.sha256(module).hexdigest(),
        scope='OS-9 L2 dedicated VDG profile; no physical hardware validation')
    (output/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    stage('complete')
    return result


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--package',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--os9-boot',type=Path,required=True)
    parser.add_argument('--columns',type=int,choices=[32,40,42,51],default=42)
    parser.add_argument('--bridge-errors-only',action='store_true',help='inject three I$Write failures and check the native bridge')
    args=parser.parse_args()
    if args.bridge_errors_only:result=check_bridge_errors(args.package,args.output,args.os9_boot)
    else:result=check(args.package,args.output,args.os9_boot,args.columns)
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
