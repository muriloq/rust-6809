#!/usr/bin/env python3
"""Prepare fresh physical-test media and verify its Rust/BASIC completion files.

An optional XRoar smoke test is explicitly separate from physical execution.
Every build has a new nonce; always start a physical run from its pristine disk.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from ebdt_disk import disk_image,read_files

ROOT=Path(__file__).resolve().parents[1]


def expectations(token):
    return {'HWTEST.BIN':bytes(((i*17)^((i>>8)*29)^75)&255 for i in range(257)),
            'HWRESULT.BIN':token+b'COCO6809'+bytes.fromhex('29b1')+b'PASS'}


def verify(disk,build,origin):
    info=json.loads((build/'hardware.json').read_text());token=bytes.fromhex(info['nonce']);files=read_files(disk.read_bytes())
    for name,data in expectations(token).items():
        if files.get(name,{}).get('data')!=data:raise ValueError('missing or wrong '+name)
    if files.get('HWRET.BIN',{}).get('data',b'').strip(b'\r\n')!=token.hex().upper().encode():raise ValueError('BASIC post-EXEC completion marker missing or stale')
    return dict(status='PASS',nonce=token.hex(),rust_result_verified=True,basic_return_verified=True,
                execution_origin=origin,disk_sha256=hashlib.sha256(disk.read_bytes()).hexdigest())


def main():
    p=argparse.ArgumentParser(__doc__);sub=p.add_subparsers(dest='action',required=True)
    make=sub.add_parser('build');make.add_argument('--output',type=Path,required=True);make.add_argument('--emulator-smoke',action='store_true');make.add_argument('--miniide',action='store_true');make.add_argument('--ide-base',type=lambda s:int(s,0),choices=[0xff50,0xff70],default=0xff50);make.add_argument('--sector-offset',type=lambda s:int(s,0),default=0)
    check=sub.add_parser('verify');check.add_argument('--build',type=Path,required=True);check.add_argument('--disk',type=Path,required=True);check.add_argument('--origin',default='unspecified')
    args=p.parse_args()
    if args.action=='verify':print(json.dumps(verify(args.disk,args.build,args.origin),indent=2));return
    out=args.output.resolve()
    if out.exists():p.error('use a fresh output directory and fresh disk for every hardware run')
    (out/'src').mkdir(parents=True);token=os.urandom(8)
    shutil.copyfile(ROOT/'examples/hardware-check/main.rs',out/'src/main.rs')
    (out/'src/nonce.rs').write_text('pub const TOKEN:[u8;8]=['+','.join(str(b) for b in token)+'];\n')
    package=out/'package'
    subprocess.run([sys.executable,str(ROOT/'tools/rustc_std.py'),str(out/'src/main.rs'),'--output',str(package),'--opt','0'],check=True)
    files=read_files((package/'test.dsk').read_bytes());launcher=files['TEST.BAS']['data']
    before=b'130 POKE &H3E10,66\r'
    after=('130 OPEN "O",#1,"HWRET.BIN"\r140 PRINT #1,"'+token.hex().upper()+'"\r150 CLOSE #1\r160 POKE &H3E10,66\r').encode()
    if launcher.count(before)!=1:raise ValueError('unexpected existing BASIC completion adapter')
    files['TEST.BAS']['data']=launcher.replace(before,after)
    disk=out/'hardware.dsk';disk.write_bytes(disk_image([(n,v['type'],v['ascii'],v['data']) for n,v in files.items()]))
    shutil.copyfile(disk,package/'test.dsk')
    sysroot=ROOT/'build/std/build.json'
    info=dict(status='PREPARED',physical_execution='NOT_RUN',physical_target='CoCo 1/2, 64 KiB, mini-IDE',nonce=token.hex(),pristine_disk_sha256=hashlib.sha256(disk.read_bytes()).hexdigest(),
              sysroot_manifest_sha256=hashlib.sha256(sysroot.read_bytes()).hexdigest(),compiler_pins=json.loads(sysroot.read_text())['pins'],
              source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (out/'src').glob('*.rs')})
    (out/'hardware.json').write_text(json.dumps(info,indent=2)+'\n')
    storage=None
    if args.miniide:
        from hdbdos import firmware,ide_image
        rom=firmware(out/'hdbdos',args.ide_base,args.sector_offset)
        image=out/'miniide.img';image.write_bytes(ide_image({0:disk.read_bytes()},4,args.sector_offset))
        storage=dict(rom=rom,ide_base=args.ide_base,sector_offset=args.sector_offset,volumes=4)
        info['miniide']=dict(ide_base=args.ide_base,sector_offset=args.sector_offset,volumes=4,physical_sector_bytes=512,
                             logical_sector_bytes=256,image_sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
                             rom_sha256=hashlib.sha256(rom.read_bytes()).hexdigest())
        (out/'hardware.json').write_text(json.dumps(info,indent=2)+'\n')
    # The identical Rust body must also satisfy its explicit oracle on the host.
    subprocess.run([str(ROOT/'.tools/bootstrap/bin/rustc'),'--edition=2024',str(out/'src/main.rs'),'-o',str(out/'host')],check=True)
    host=out/'host-execution';host.mkdir()
    run=subprocess.run([str(out/'host')],input=b'K',capture_output=True,cwd=host,timeout=30)
    (host/'output').write_bytes(run.stdout+run.stderr)
    if run.returncode or b'PASS HARDWARE CRC=29B1' not in run.stdout:raise ValueError('host hardware-probe oracle failed')
    for name,data in expectations(token).items():
        if (host/name).read_bytes()!=data:raise ValueError('host probe file mismatch')
    if args.emulator_smoke:
        from test_std import execute
        folder=out/'xroar';folder.mkdir()
        execute(folder,package,'hardware_probe',vector=dict(stdin_hex='4b',target_output_contains=['PASS HARDWARE CRC=29B1'],expected_files={n:b.hex() for n,b in expectations(token).items()}),storage=storage)
        result=verify(folder/'test.dsk',out,'xroar-hdbdos-ide' if storage else 'xroar-floppy')
        (folder/'result.json').write_text(json.dumps(result,indent=2)+'\n')
        info['emulator_smoke']='PASS';(out/'hardware.json').write_text(json.dumps(info,indent=2)+'\n')
    print(disk)


if __name__=='__main__':main()
