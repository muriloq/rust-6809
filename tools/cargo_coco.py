#!/usr/bin/env python3
"""Build a no_std Cargo static library and package it through the existing CoCo pipeline."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
from smoke import ROOT, build_rom, command, pack_disk
from native_cc import driver, compile_c


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--manifest-path',type=Path,required=True)
    parser.add_argument('--target',choices=['decb','rom','os9'],default='rom')
    parser.add_argument('--release',action='store_true')
    parser.add_argument('--no-panic-locations',action='store_true',help='omit panic source locations to save target RAM')
    parser.add_argument('--memory-profile',choices=['default','hdbdos-64k'],default='default',help='hdbdos-64k: run with ROM unmapped and use low-RAM firmware gates')
    parser.add_argument('--all-ram',dest='memory_profile',action='store_const',const='hdbdos-64k',help='alias for --memory-profile hdbdos-64k')
    parser.add_argument('--features',action='append',default=[],help='Cargo feature list; may be repeated')
    parser.add_argument('--irq',action='store_true',help='ROM only: link the VSYNC handler; application exports coco_irq_callback')
    parser.add_argument('--console-buffer',action='store_true',help='DECB: reserve low-RAM display/canvas symbols and package a PCLEAR 7 console launcher')
    parser.add_argument('--graphics-double-buffer',action='store_true',help='DECB: two 6 KiB framebuffers, PCLEAR 8, low-RAM tables, DP $4D and code $4E00')
    parser.add_argument('--decb-dp-page',type=lambda value:int(value,0),help='DECB overlay page, with BASIC stack below this page')
    parser.add_argument('--console-menu-pages',action='store_true',help='link the 64 KiB paged console menu component')
    parser.add_argument('--output',type=Path,default=ROOT/'build/application')
    args=parser.parse_args()
    banked=args.memory_profile=='hdbdos-64k'
    if banked and args.target!='decb':parser.error('hdbdos-64k requires --target decb (HDB-DOS or Disk BASIC)')
    if args.irq and args.target!='rom':parser.error('--irq requires cartridge ROM')
    if args.console_buffer and args.target!='decb':parser.error('--console-buffer requires --target decb')
    if args.graphics_double_buffer and (args.target!='decb' or args.console_buffer):parser.error('--graphics-double-buffer requires DECB without --console-buffer')
    if args.decb_dp_page is not None and (args.target!='decb' or banked or args.console_buffer or args.graphics_double_buffer or not 0x0e <= args.decb_dp_page < 0x7f):
        parser.error('--decb-dp-page requires a ROM-mapped DECB build and a page in $0E..$7E')
    if args.console_menu_pages and (not banked or args.console_buffer or args.graphics_double_buffer):parser.error('--console-menu-pages requires --all-ram and its own layout')
    folder=args.output.resolve();folder.mkdir(parents=True,exist_ok=True)
    manifest=args.manifest_path.resolve()
    triple={'rom':'mc6809-unknown-none','decb':'mc6809-unknown-decb','os9':'mc6809-unknown-os9'}[args.target]
    target=ROOT/'targets'/(triple+'.json')
    if args.target!='rom':
        from platform_services import build
        build(folder/'platform',args.target,banked=banked)
    env=dict(os.environ,RUSTC=str(ROOT/'tools/rustc_coco.py'),RUSTC_BOOTSTRAP='1',
             CARGO_HOME=str(ROOT/'.tools/cargo'),CARGO_TARGET_DIR=str(folder/'cargo'),
             RUSTFLAGS='-Zunstable-options --sysroot '+str(ROOT/'build/sysroot')+' -Cpanic=abort -Lnative='+str(folder/'platform'))
    if banked:env['RUSTFLAGS']+=' --cfg coco_all_ram --check-cfg=cfg(coco_all_ram)'
    if args.no_panic_locations:env['RUSTFLAGS']+=' -Zlocation-detail=none'
    if args.target!='rom':env['COCO_PLATFORM_ARCHIVE']=str(folder/'platform/libcoco_platform.a')
    cmd=[str(ROOT/'.tools/bootstrap/bin/cargo'),'build','-Zjson-target-spec','--offline','--message-format=json',
         '--manifest-path',str(manifest),'--target',str(target),'--config','profile.dev.package.hashbrown.opt-level=2',
         '--config','profile.dev.package.libm.opt-level=2',
         '--config','profile.dev.package.libm.overflow-checks=false',
         '--config','profile.dev.package.libm.debug-assertions=false',
         '--config','profile.dev.package.libm.debug=0',
         '--config','profile.dev.incremental=false']
    if args.release:cmd.append('--release')
    for features in args.features:cmd+=['--features',features]
    run=subprocess.run(cmd,cwd=manifest.parent,env=env,text=True,capture_output=True)
    (folder/'cargo.log').write_text(run.stdout+run.stderr)
    if run.returncode:raise RuntimeError('Cargo failed; see '+str(folder/'cargo.log'))
    archives=[]
    for line in run.stdout.splitlines():
        item=json.loads(line)
        if item.get('reason')=='compiler-artifact' and 'staticlib' in item.get('target',{}).get('crate_types',[]):
            archives.extend(Path(p) for p in item['filenames'] if p.endswith('.a'))
    if len(archives)!=1:raise RuntimeError('application must produce exactly one staticlib exporting coco_main() -> u16')
    shutil.copyfile(archives[0],folder/'regression.o') # lld recognizes the archive magic.
    adapter=folder/'entry.c';adapter.write_text('extern unsigned int coco_main(void);\nint main(void) {return (int)coco_main();}\n')
    if args.target=='os9':adapter.write_text('extern unsigned int coco_main(void); extern int coco_runtime_capture_args(int,const char *const*); int main(int argc,char **argv){if(coco_runtime_capture_args(argc,(const char *const*)argv))return 7;return coco_main();}\n')
    if banked:adapter.write_text('extern unsigned int coco_main(void); extern unsigned int coco_exit_status; int main(void){return coco_exit_status=coco_main();}\n')
    clang=driver(args.target)
    libraries=ROOT/'build/sysroot/lib/rustlib'/triple/'lib'
    level='2' if args.release else '0'
    if args.target=='rom':
        probes=[ROOT/'runtime/critical.S',ROOT/'runtime/basic_rom.S',ROOT/'runtime/interrupts.S',ROOT/'runtime/services.c',ROOT/'runtime/rom_abort.S',*([ROOT/'runtime/irq.S'] if args.irq else [])]
        build_rom(folder,level,str(clang),libraries,probes,adapter,patched_c=True)
        artifact=folder/'test.rom'
    else:
        artifact=folder/('test.bin' if args.target=='decb' else 'test.os9')
        flags=['-Wl,--gc-sections','-Wl,-Map='+str(folder/'program.map')]
        if (args.graphics_double_buffer and not banked) or args.decb_dp_page is not None:
            source=(ROOT/'.sources/mc6809/lib/clang/24/lib/mc6809-unknown-decb/mc6809-decb.lds').read_text()
            if '__dp_base = 0x3f;' not in source:raise RuntimeError('unexpected DECB SDK layout')
            script=folder/'double-buffer.lds'
            page=0x4d if args.graphics_double_buffer else args.decb_dp_page
            script.write_text(source.replace('__dp_base = 0x3f;',f'__dp_base = {page:#x};'))
            flags+=['-T'+str(script)]
            if args.graphics_double_buffer:flags+=['-Wl,-T,'+str(ROOT/'runtime/graphics-double-buffer.ld')]
        if banked:
            flags+=['-T'+str(ROOT/'runtime/decb-std-banked.ld')]
            if args.console_buffer:flags+=['-Wl,--defsym=__coco_dp_base=0x3f']
            if args.graphics_double_buffer:flags+=['-Wl,--defsym=__coco_dp_base=0x4d']
            if args.console_menu_pages:flags+=['-Wl,--defsym=__coco_dp_base=0x65','-Wl,-T,'+str(ROOT/'runtime/console-menu-pages.ld')]
        if args.console_buffer:flags+=['-Wl,-T,'+str(ROOT/'runtime/console-buffer.ld')]
        if args.target=='os9':flags+=['-Wl,--os9-name=application','-Wl,--defsym=__heap_size=128','-Wl,--defsym=__os9_mem_request=4096']
        native=[]
        if banked:
            from all_ram import native as banked_native
            native=banked_native(folder/'banked-native')
        elif args.target!='os9':native=[ROOT/'runtime/services_decb.S',ROOT/'runtime/critical.S',ROOT/'runtime/basic_rom.S',ROOT/'runtime/interrupts.S']
        command([clang,'-mcpu=mc6809','-O'+level,'-ffunction-sections','-fdata-sections',adapter,ROOT/'runtime/mulhi.c',*native,
                 folder/'regression.o',folder/'platform/libcoco_platform.a',*flags,'-o',artifact],folder/'link.log','ASSEMBLE_OR_LINK_FAIL')
        if args.target=='decb' and not args.console_menu_pages:
            loader=b'10 PCLEAR 7\r20 CLEAR 200,&H3EFF\r30 LOADM "TEST.BIN"\r40 EXEC\r50 POKE &H3E10,66\r' if args.console_buffer else None
            if args.graphics_double_buffer:loader=b'10 PCLEAR 8\r20 CLEAR 200,&H43FF\r30 LOADM "TEST.BIN"\r40 EXEC\r50 POKE &H4C40,66\r'
            if args.decb_dp_page is not None:
                loader=(f'10 PCLEAR 1\r20 CLEAR 200,&H{(args.decb_dp_page<<8)-1:X}\r'
                        '30 LOADM "TEST.BIN"\r40 EXEC\r50 POKE &H4C40,66\r').encode()
            if banked:
                from all_ram import package
                package(artifact,folder/'test.dsk',args.console_buffer,graphics=args.graphics_double_buffer)
            else:pack_disk(artifact,folder/'test.dsk',loader=loader,minimum=(args.decb_dp_page or 0x3f)<<8)
            artifact=folder/'test.dsk'
    (folder/'application.json').write_text(json.dumps(dict(manifest=str(manifest),target=triple,release=args.release,
                                                         artifact=str(artifact),memory_profile=('decb-paged-console-menu' if args.console_menu_pages else 'decb-double-buffer' if args.graphics_double_buffer else args.memory_profile),execution='NOT_RUN'),indent=2)+'\n')
    if banked and not args.console_menu_pages:
        from all_ram import usage
        (folder/'memory-layout.json').write_text(json.dumps(usage(folder/'program.map',args.console_buffer,graphics=args.graphics_double_buffer),indent=2)+'\n')
    if args.target!='rom':shutil.copyfile(folder/'platform/build.json',folder/'platform-services.json')
    print(artifact)


if __name__=='__main__':main()
