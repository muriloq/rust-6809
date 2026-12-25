#!/usr/bin/env python3
"""Build and execute returning all-RAM programs on Disk BASIC and HDB-DOS."""
import argparse,hashlib,json,os,shutil,subprocess,sys,traceback
from pathlib import Path
from coco import CoCo,RunnerError
from smoke import ROOT,symbols
from ebdt_disk import read_files
from hdbdos import firmware,ide_image,extract_volume
from std_disk_gate import prepare,release

CASES={'io':'examples/runtime-io/Cargo.toml','swap':'examples/all-ram/Cargo.toml','swap6':'examples/all-ram/Cargo.toml','swap-large':'examples/all-ram/Cargo.toml','console':'examples/console-demo/Cargo.toml'}
def execute(package,folder,storage,rom,case):
    disk=folder/'test.dsk';disk.write_bytes(prepare((package/'test.dsk').read_bytes()))
    media=disk;options={}
    if storage=='hdbdos':
        media=folder/'test.img';media.write_bytes(ide_image({0:disk.read_bytes()}));options=dict(firmware_rom=rom)
    cache_bytes=6144 if case=='swap6'else 8192
    pages=352 if case=='swap-large'else 128
    labels=symbols(package/'program.map');raw=(package/'test.bin').read_bytes();start=int.from_bytes(raw[3:5],'big');length=int.from_bytes(raw[1:3],'big')
    with CoCo(media,folder/'xroar.log',storage,pseudo_regs=True,**options)as machine:
        r=machine.remote;r.sock.settimeout(120);release(r)
        r.until(labels['std_banked_start']);original=r.registers();basic_return=int.from_bytes(r.read(original['s'],2),'big')
        r.until(labels['_start']);entry=r.registers()
        if not entry['sam']&0x8000 or entry['cc']&0x50!=0x50:raise RunnerError('all-RAM entry/masks differ')
        high=max(start,0x8000);end=start+length
        if end>high and r.read(high,end-high)!=raw[5+high-start:5+length]:raise RunnerError('staged upper RAM differs from initialized payload')
        basic_start=int.from_bytes(r.read(0x19,2),'big');basic_end=int.from_bytes(r.read(0x1b,2),'big');basic=r.read(basic_start,basic_end-basic_start)
        r.write(0x1800,b'\xa5'*16);r.write(0x2600,b'\x5a'*16)
        high_entry=None
        if case.startswith('swap'):
            address=labels['coco_all_ram_demo::run'];r.until(address);high_entry=r.registers()
            if address<0x8000 or not high_entry['sam']&0x8000:raise RunnerError('probe is not executing above the ROM edge')
            if r.read(labels['coco_all_ram_demo::CACHE'],cache_bytes)!=bytes(cache_bytes):raise RunnerError('upper BSS was not zero initialized')
        r.until(labels['std_banked_resume']);returned=r.registers()
        if returned['s']!=entry['s']+2 or returned['dp']!=entry['dp']:raise RunnerError('CRT stack/DP not restored')
        actual=int.from_bytes(r.read(labels['coco_exit_status'],2),'big')
        if actual!=0:raise RunnerError('application error '+str(actual))
        r.until(basic_return);resume=r.registers()
        if resume['cc']&0x50!=original['cc']&0x50 or resume['s']!=original['s']+2 or resume['dp']!=original['dp']:raise RunnerError('original BASIC masks/stack/DP not restored')
        if r.command('Z2,3e10,1')!='OK':raise RunnerError('BASIC completion watchpoint failed')
        if r.command('c')!='S05'or r.read(0x3e10,1)!=b'B':raise RunnerError('BASIC did not resume')
        r.command('z2,3e10,1');restored=r.registers()
        if restored['sam']&0x8000:raise RunnerError('ROM mapping was not restored')
        expected=(Path(os.environ.get('COCO_ROMS','/home/muriloq/ebdt/web-emulators/coco'))/'extbas11.rom').read_bytes()[:64]
        if r.read(0x8000,64)!=expected:raise RunnerError('restored ROM bytes differ')
        if r.read(basic_start,basic_end-basic_start)!=basic:raise RunnerError('BASIC program overwritten')
        if r.read(0x1800,16)!=b'\xa5'*16 or r.read(0x2600,16)!=b'\x5a'*16:raise RunnerError('stack/application boundary guard modified')
        screen=bytes(b&63 for b in r.read(0x400,512))
        messages=['ALL-RAM SWAP OK','RETURNING TO BASIC']if case.startswith('swap')else['RUNTIME IO OK']
        for message in messages:
            if bytes(b&63 for b in message.encode())not in screen:raise RunnerError('missing firmware output '+message)

    if storage=='hdbdos':disk.write_bytes(extract_volume(media.read_bytes(),0))
    if case.startswith('swap'):
        actual=read_files(disk.read_bytes())['RUST.SWP']['data']
        expected=bytes(((p*13)&255)^(((p>>8)*91)&255)^((i*7)&255)for p in range(pages)for i in range(256))+b'\x5a'*cache_bytes+bytes(8192-cache_bytes)
        if actual!=expected:raise RunnerError('independent swap-file oracle differs')
    return dict(verified=True,status='PASS',entry=entry,high_code_entry=high_entry,returned_to_basic=True,
                upper_initialized_bytes=max(0,end-high),basic_program_preserved=True,swap_bytes_verified=pages*256+8192 if case.startswith('swap')else 0,
                artifact_sha256=hashlib.sha256((package/'test.dsk').read_bytes()).hexdigest())

def fingerprints(case):
    paths=[]
    for crate in ['coco-runtime','coco-graphics','coco-video','coco-console']:
        paths+=list((ROOT/'crates'/crate/'src').rglob('*.rs'))
    paths+=[ROOT/name for name in ['tools/all_ram.py','tools/cargo_coco.py','tools/platform_services.py','runtime/basic_banked.c','runtime/basic_rom.S','runtime/std_banked.S','runtime/std_banked.c','runtime/std_bank_stage.S','runtime/decb-std-banked.ld','runtime/decb-bank-bounds.ld','runtime/decb-bank-stage.ld','runtime/std_decb_fs.c','runtime/decb_fs.c','runtime/decb_fs.h','runtime/services.c','runtime/critical.S','runtime/interrupts.S']]
    manifest=ROOT/CASES[case];paths+=[manifest,manifest.parent/'src/lib.rs']
    return {str(path.relative_to(ROOT)):hashlib.sha256(path.read_bytes()).hexdigest()for path in paths}

def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--case',action='append',choices=CASES);p.add_argument('--storage',action='append',choices=['decb','hdbdos']);p.add_argument('--package',type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists():p.error('use a fresh output directory')
    out.mkdir(parents=True);cases=a.case or list(CASES);storages=a.storage or ['decb','hdbdos']
    if a.package and len(cases)!=1:p.error('--package requires exactly one --case')
    os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');rom=firmware(out/'firmware')if'hdbdos'in storages else None
    rows=[]
    for case in cases:
        before=fingerprints(case)
        package=a.package.resolve()if a.package else out/case/'package'
        if not a.package:
            package.mkdir(parents=True)
            cmd=[sys.executable,str(ROOT/'tools/cargo_coco.py'),'--manifest-path',str(ROOT/CASES[case]),'--target','decb','--release','--all-ram','--output',str(package)]
            if case=='swap-large':cmd+=['--features','large-swap']
            if case=='swap6':cmd+=['--features','cache6']
            if case=='console':cmd+=['--console-buffer','--features','columns51']
            with (package/'build.log').open('w')as log:subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
        for storage in storages:
            folder=out/case/storage;folder.mkdir(parents=True)
            row=dict(case=case,storage=storage,source_sha256=before)
            if fingerprints(case)!=before:raise RunnerError('sources changed during build/execution')
            try:
                if case=='console':
                    from test_console_example import check
                    transport=dict(rom=rom)if storage=='hdbdos'else None
                    row.update(check(package,folder,51,storage=transport))
                else:row.update(execute(package,folder,storage,rom,case))
            except Exception as error:
                row.update(status='FAIL',verified=False,detail=str(error));(folder/'exception.log').write_text(traceback.format_exc())
            (folder/'result.json').write_text(json.dumps(row,indent=2)+'\n');rows.append(row);print(case,storage,row['status'],row.get('detail',''),flush=True)
    status='FAIL'if any(r['status']=='FAIL'for r in rows)else'PASS'
    (out/'summary.json').write_text(json.dumps(dict(status=status,compiler_sha256=hashlib.sha256((ROOT/'build/rust/host/stage1/bin/rustc').read_bytes()).hexdigest(),verified=sum(r['verified']for r in rows),results=rows),indent=2)+'\n')
    return 0 if status=='PASS'else 1
if __name__=='__main__':raise SystemExit(main())
