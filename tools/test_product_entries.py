#!/usr/bin/env python3
"""Execute the included Cargo template's actual packaged entry points, unchanged."""
import argparse,hashlib,json,os,shutil,subprocess
from pathlib import Path
from coco import CoCo,RunnerError,TrapError
from native_cc import driver
from smoke import ROOT,StageFailure,command,symbols

SCREEN=bytes(c&0x3f for c in b'RUST ON THE COCO')


def screen_product(folder,source,target,expected=42,screen=SCREEN,scan_screen=False):
    suffix='.rom' if target=='rom' else '.dsk'
    artifact=folder/('test'+suffix);shutil.copyfile(source/('test'+suffix),artifact)
    with CoCo(artifact,folder/'xroar.log',target) as machine:
        remote=machine.remote
        if target=='rom':
            labels=symbols(source/'program.map');remote.until(labels['rom_complete'])
            regs=remote.registers()
            if regs['x']!=expected:raise StageFailure('WRONG_RESULT',f'ROM entry result differs from {expected}')
            if regs['s']!=0x3d00 or regs['dp']!=0x20:raise RunnerError('ROM entry stack/DP mismatch')
            if remote.read(0x3500,16)!=b'\xa5'*16:raise RunnerError('ROM stack guard mismatch')
            if remote.read(0xc000,0x3f00)!=artifact.read_bytes()[:0x3f00]:raise RunnerError('product ROM bytes differ')
        else:
            # Existing TEST.BAS writes this strobe only after EXEC returns.
            if remote.command('Z2,3e10,1')!='OK':raise RunnerError('BASIC completion watchpoint unavailable')
            for _ in range(16):
                if remote.read(0x3e10,1)==b'B':break
                if remote.command('c')!='S05':raise TrapError('product stopped before BASIC completion')
            else:raise TimeoutError('BASIC product did not complete')
            remote.command('z2,3e10,1')
        actual=remote.read(0x0400,512 if scan_screen else len(screen))
        (folder/'screen.bin').write_bytes(actual)
        matches=screen in bytes(b&63 for b in actual) if scan_screen else actual==screen
        if not matches:raise StageFailure('WRONG_RESULT','product display bytes differ')
    return dict(completed=True,screen_hex=actual.hex(),result=expected if target=='rom' else None,
                result_transport='X at rom_complete' if target=='rom' else 'display plus existing BASIC return strobe')


def os9_product(folder,source,expected=42,files=None,redirect_stdout=None,redirect_stdin=None,stderr_file=None,initial_files=None,file_contains=None,boot_disk=None,keyboard_key=None,keyboard_driver=None,simulated_seconds=240,wall_seconds=60):
    if keyboard_key is not None and keyboard_driver is not None:raise ValueError("choose keyboard_key or keyboard_driver")
    interactive=keyboard_key is not None or keyboard_driver is not None
    if simulated_seconds<=0 or wall_seconds<=0:raise ValueError("timeouts must be positive")
    # Reuse the independent fork/wait supervisor; change only the child name.
    assembly=(ROOT/'runtime/os9_supervisor.S').read_text()
    if assembly.count('.ascii "regression\\r"')!=1:raise RuntimeError('supervisor name moved')
    assembly=assembly.replace('.ascii "regression\\r"','.ascii "application\\r"')
    if interactive:
        # Test supervisor only: signal after a real F$Fork. The child package
        # stays byte-for-byte unchanged; the emulator supplies a physical key.
        needle='    bcs fork_failed\n    pshs a'
        if assembly.count(needle)!=1:raise RunnerError('fork marker site moved')
        assembly=assembly.replace(needle,'    bcs fork_failed\n    pshs a,x\n    lda #0x51\n    sta 0xff7d\n    puls a,x\n    pshs a')
    (folder/'supervisor.S').write_text(assembly)
    flags=['-mcpu=mc6809','-O2','-DOS9_COCO3=1','-Wl,--gc-sections','-Wl,--defsym=__heap_size=128','-Wl,--defsym=__os9_mem_request=4096']
    supervisor=ROOT/'runtime/os9_supervisor.c'
    if stderr_file:
        supervisor=folder/'supervisor.c'
        code=(ROOT/'runtime/os9_supervisor.c').read_text().replace('int main(void) {','int main(void) { close(2); if(open('+json.dumps(stderr_file)+', O_WRONLY|O_CREAT|O_TRUNC,3)!=2)return 9;')
        supervisor.write_text(code)
    command([driver('os9'),*flags,supervisor,folder/'supervisor.S',ROOT/'runtime/os9_mmu_padding.S','-o',folder/'runner.os9'],folder/'build.log','ASSEMBLE_OR_LINK_FAIL')
    command([driver('os9'),*flags,'-DOS9_EMULATOR_COMPLETE=1',ROOT/'runtime/os9_completion.c','-o',folder/'finish.os9'],folder/'build.log','ASSEMBLE_OR_LINK_FAIL')
    disk=folder/'test.dsk';shutil.copyfile(boot_disk or ROOT/'build/os9/nitros9-l2/boot.dsk',disk)
    (folder/'startup').write_bytes(b'runner'+(b' <'+redirect_stdin.encode() if redirect_stdin else b'')+(b' >'+redirect_stdout.encode() if redirect_stdout else b'')+b'\rfinish\r')
    utility=ROOT/'.sources/toolshed/build/unix/os9/os9'
    def tool(*args):command([utility,*args],folder/'disk.log','RUNNER_ERROR')
    for src,name in [(source/'test.os9','CMDS/application'),(folder/'runner.os9','CMDS/runner'),(folder/'finish.os9','CMDS/finish'),(folder/'startup','startup')]:
        tool('copy','-r',src,str(disk)+','+name)
    for name,content in (initial_files or {}).items():
        (folder/name).write_bytes(content);tool('copy','-r',folder/name,str(disk)+','+name)
    for name in ['application','runner','finish']:tool('attr','-q','-e','-pe','-pr',str(disk)+',CMDS/'+name)
    roms=Path(os.environ.get('COCO_ROMS','/home/muriloq/ebdt/web-emulators/coco'))
    cmd=[str(Path(os.environ.get('XROAR','~/xroar/bin/xroar')).expanduser()),'-c','/dev/null','-machine','coco3','-machine-cpu','6809','-ram','512',
         '-extbas',str(Path(os.environ.get('COCO3_ROM',ROOT/'.tools/coco3/coco3-complete.rom'))),'-cart','rsdos','-cart-rom',str(roms/'disk11.rom'),
         '-ui','null','-ao','null','-no-ratelimit','-load-fd0',str(disk),'-type','DOS\r','-timeout',str(simulated_seconds),'-trap','read=0xff7e','-trap-range','1','-trap-timeout','0.01']
    with (folder/'xroar.log').open('w') as log:
        if not interactive:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=wall_seconds,check=True)
        else:
            from coco import Remote,startup_lease
            from bench_measure import monitor
            import socket,time
            with startup_lease():
                with socket.socket()as listener:
                    listener.bind(('127.0.0.1',0));port=listener.getsockname()[1]
                cmd+=['-gdb','-gdb-ip','127.0.0.1','-gdb-port',str(port),'-gdb-pseudo-regs']
                run=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT);remote=None
                try:
                    deadline=time.monotonic()+30
                    while remote is None:
                        if run.poll()is not None:raise RunnerError('emulator exited before keyboard attach')
                        try:remote=Remote(port)
                        except ConnectionRefusedError:
                            if time.monotonic()>deadline:raise TimeoutError('keyboard GDB attach')
                            time.sleep(.05)
                except BaseException:run.kill();run.wait();raise
            try:
                remote.sock.settimeout(60)
                if monitor(remote,'input version')!='coco-input-v1':raise RunnerError('input-enabled emulator required')
                if monitor(remote,'input reset'):raise RunnerError('keyboard reset failed')
                if remote.command('Z2,ff7d,1')!='OK':raise RunnerError('fork marker watchpoint unavailable')
                if remote.command('c')!='S05'or remote.registers()['a']!=0x51:raise RunnerError('fork marker missing')
                if keyboard_driver is not None:keyboard_driver(remote)
                elif monitor(remote,f'input key {keyboard_key} 1'):raise RunnerError('keyboard stimulus failed')
                remote.command('z2,ff7d,1')
                if remote.command('D')!='OK':raise RunnerError('keyboard detach failed')
                run.wait(timeout=wall_seconds)
                if run.returncode:raise RunnerError('keyboard product emulator failed')
            finally:
                remote.close()
                if run.poll()is None:run.kill();run.wait()
    for name in ['status','done']:tool('copy',str(disk)+','+name,folder/name)
    status=(folder/'status').read_bytes();done=(folder/'done').read_bytes()
    if done!=b'DONE \r':raise TimeoutError('product startup did not complete')
    if len(status)!=6 or status[:4]!=b'EXIT' or int.from_bytes(status[4:],'big')>=256:raise RunnerError('invalid product exit packet: '+status.hex())
    if status!=b'EXIT'+expected.to_bytes(2,'big'):raise StageFailure('WRONG_RESULT',f'product exit differs from {expected}: '+status.hex())
    for name,content in (files or {}).items():
        tool('copy',str(disk)+','+name,folder/name)
        if (folder/name).read_bytes()!=content:raise StageFailure('WRONG_RESULT','product file differs: '+name)
    for name,needles in (file_contains or {}).items():
        tool('copy',str(disk)+','+name,folder/name)
        actual=(folder/name).read_bytes()
        if any(needle not in actual for needle in needles):raise StageFailure('WRONG_RESULT','product diagnostic text differs: '+name)
    return dict(completed=True,result=expected,result_transport='independent F$Fork/F$Wait exit packet',status_packet=status.hex())


def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('--application-results',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if out.exists():p.error('refusing to overwrite product evidence')
    out.mkdir(parents=True);rows=[]
    for target in ['decb','rom','os9']:
        for opt in ['0','2']:
            source=args.application_results.resolve()/target/('O'+opt)/'package';folder=out/target/('O'+opt);folder.mkdir(parents=True)
            suffix={'decb':'.dsk','rom':'.rom','os9':'.os9'}[target];artifact=source/('test'+suffix)
            row=dict(target=target,opt=opt,artifact=str(artifact),artifact_sha256=hashlib.sha256(artifact.read_bytes()).hexdigest())
            try:
                row.update(os9_product(folder,source) if target=='os9' else screen_product(folder,source,target));row.update(status='PASS',verified=True)
            except Exception as error:
                status=error.status if isinstance(error,StageFailure) else 'TIMEOUT' if isinstance(error,(TimeoutError,subprocess.TimeoutExpired)) else 'PANIC_OR_TRAP' if isinstance(error,TrapError) else 'RUNNER_ERROR'
                row.update(status=status,verified=False,detail=str(error))
            (folder/'result.json').write_text(json.dumps(row,indent=2)+'\n');rows.append(row);print(target,opt,row['status'],flush=True)
    status='PASS' if all(r['verified'] for r in rows) else 'FAIL';(out/'summary.json').write_text(json.dumps(dict(status=status,results=rows),indent=2)+'\n')
    return 0 if status=='PASS' else 1


if __name__=='__main__':raise SystemExit(main())
