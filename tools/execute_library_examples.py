#!/usr/bin/env python3
"""Execute the unchanged packaged guide examples and record real product results."""
import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path
from bench_measure import monitor
from coco import CoCo, RunnerError
from smoke import ROOT, symbols
from test_product_entries import os9_product

def _decb_product_once(package,folder,interactive,startup_poll=0.05):
    labels=symbols(package/'program.map')
    def stage(name): (folder/'stage.txt').write_text(name+'\n')
    stage('starting emulator')
    disk=folder/'test.dsk';shutil.copyfile(package/'test.dsk',disk)
    with CoCo(disk,folder/'xroar.log','decb',pseudo_regs=True,startup_poll=startup_poll)as machine:
        remote=machine.remote
        metadata=package/'application.json'
        banked=metadata.exists()and json.loads(metadata.read_text()).get('memory_profile')=='hdbdos-64k'
        # Match the dedicated all-RAM disk verifier's budget. Its 40/96 KiB
        # disk workloads exceed Remote's default ten-second socket timeout.
        remote.sock.settimeout(120 if banked else 60)
        stage('waiting for coco_main');remote.until(labels['coco_main']);entry=remote.registers()
        returned_to=int.from_bytes(remote.read(entry['s'],2),'big')
        if interactive:
            remote.until(labels['coco_basic_poll'])
            if monitor(remote,'input version')!='coco-input-v1':raise RunnerError('input-enabled emulator required')
            monitor(remote,'input reset')
            # Initialize firmware edge history with one real neutral scan.
            regs=remote.registers();poll_return=int.from_bytes(remote.read(regs['s'],2),'big')
            remote.until(poll_return);remote.until(labels['coco_basic_poll'])
            monitor(remote,'input key 81 1')
        stage('waiting for coco_main return');remote.until(returned_to);returned=remote.registers()
        if interactive:monitor(remote,'input reset')
        if returned['x']!=0:raise RunnerError('coco_main error '+str(returned['x']))
        if returned['s']!=entry['s']+2 or returned['dp']!=entry['dp']:raise RunnerError('entry stack/DP not restored')
        stage('waiting for BASIC completion')
        if remote.command('Z2,3e10,1')!='OK':raise RunnerError('completion watchpoint unavailable')
        if remote.command('c')!='S05'or remote.read(0x3e10,1)!=b'B':raise RunnerError('BASIC did not resume')
        remote.command('z2,3e10,1')
    return dict(result=0,result_transport='coco_main X plus original BASIC completion strobe',returned_to_basic=True,execution_disk=str(disk),execution_disk_sha256=hashlib.sha256(disk.read_bytes()).hexdigest())


def decb_product(package,folder,interactive):
    # A short program can finish before XRoar accepts the first debugger
    # connection. Retry only an entry-breakpoint timeout; program failures
    # after entry remain failures. Preserve the entire first attempt.
    artifact_sha256=hashlib.sha256((package/'test.dsk').read_bytes()).hexdigest()
    try:return _decb_product_once(package,folder,interactive)
    except TimeoutError:
        stage=folder/'stage.txt'
        if not stage.exists()or stage.read_text().strip()!='waiting for coco_main':raise
        retry=folder/'startup-retry';retry.mkdir()
        if hashlib.sha256((package/'test.dsk').read_bytes()).hexdigest()!=artifact_sha256:raise RunnerError('artifact changed before startup retry')
        result=_decb_product_once(package,retry,interactive,startup_poll=0.001)
        result['startup_retry']=dict(reason='entry breakpoint was not reached before debugger timeout',
                                    initial_attempt=str(folder),artifact_sha256=artifact_sha256)
        return result

def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--builds',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--os9-boot',type=Path,required=True);p.add_argument('--case',action='append')
    a=p.parse_args();out=a.output.resolve()
    if out.exists():p.error('use a fresh evidence directory')
    out.mkdir(parents=True)
    os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
    builds=json.loads((a.builds/'summary.json').read_text())['results'];rows=[]
    for build in builds:
        if a.case and build['id']not in a.case:continue
        row=dict(build);folder=out/build['id']/build['target'];folder.mkdir(parents=True)
        artifact=Path(build['artifact']);package=artifact.parent
        if row['build']!='PASS':row.update(execution='BUILD_FAILED',verified=False)
        else:
            try:
                if hashlib.sha256(artifact.read_bytes()).hexdigest()!=row['artifact_sha256']:raise RunnerError('artifact changed since build')
                result=decb_product(package,folder,row['interactive'])if row['target']=='decb'else os9_product(folder,package,expected=0,boot_disk=a.os9_boot.resolve(),keyboard_key=81 if row['interactive']else None,redirect_stdin='/term'if row['interactive']else None,simulated_seconds=2400 if row['interactive']else 240)
                row.update(result);row.update(execution='PASS',verified=True)
            except Exception as error:row.update(execution='FAIL',verified=False,detail=str(error))
        (folder/'result.json').write_text(json.dumps(row,indent=2)+'\n');rows.append(row)
        print(row['id'],row['target'],row['execution'],row.get('detail',''),flush=True)
    status='FAIL'if any(row['execution']in ['FAIL','BUILD_FAILED']for row in rows)else'PASS'
    (out/'summary.json').write_text(json.dumps(dict(status=status,verified=sum(row.get('verified',False)for row in rows),results=rows),indent=2)+'\n')
    return 0 if status=='PASS'else 1
if __name__=='__main__':raise SystemExit(main())
