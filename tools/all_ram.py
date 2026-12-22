"""Shared all-RAM staging for returning Disk BASIC/HDB-DOS applications."""
import subprocess
from pathlib import Path
from smoke import ROOT,validate_decb
from ebdt_disk import disk_image,read_files

PROFILE='hdbdos-64k'
MAXIMUM=0xfe00

def layout(console=False, *, graphics=False):
    base=0x4d00 if graphics else 0x3f00 if console else 0x2700
    return dict(profile=PROFILE,rom_mapped_during_application=False,returns_to_basic=True,
                load_address=base,direct_page_address=base,direct_page_register=base>>8,text_start=base+256,application_end=MAXIMUM,
                code_data_bss_heap_budget=MAXIMUM-base-256,stack_top_limit=0x43ff if graphics else 0x3eff if console else 0x23ef,
                console_buffers=console,interrupts='IRQ/FIRQ masked',
                scope='64 KiB machine mapping; firmware workspace, screen, stack, loader and hardware remain reserved')

def stage_gate(folder, *, packed=False, address=0x2500):
    folder=Path(folder)
    subprocess.run([str(ROOT/'.sources/mc6809/bin/mc6809-decb-clang'),'-mcpu=mc6809','-nostdlib',
                    '-T'+str(ROOT/'runtime/decb-bank-stage.ld'),
                    f'-Wl,--defsym=__coco_stage_address={address:#x}',
                    *(['-DCOCO_PACKED_STAGE'] if packed else []),str(ROOT/'runtime/std_bank_stage.S'),'-o',str(folder/'bank.bin')],check=True,capture_output=True)
    gate=(folder/'bank.bin').read_bytes()
    validate_decb(gate,minimum=address,maximum=address+0x100)
    return gate


def package(binary,disk,console=False, *, graphics=False):
    config=layout(console,graphics=graphics);start=config['load_address'];raw=Path(binary).read_bytes()
    validate_decb(raw,minimum=start,maximum=MAXIMUM)
    size=int.from_bytes(raw[1:3],'big')
    if len(raw)!=size+10 or int.from_bytes(raw[3:5],'big')!=start:
        raise ValueError('all-RAM staging requires one contiguous DECB load record at the selected direct page')
    payload=raw[5:5+size];entry=int.from_bytes(raw[-2:],'big');padded=payload+bytes((-len(payload))%256)
    if start+len(padded)>MAXIMUM:raise ValueError('padded payload exceeds all-RAM application region')
    gate=stage_gate(Path(disk).parent)
    pages=8 if graphics else 7 if console else 1
    launcher=(f"10 PCLEAR {pages}\r20 CLEAR 200,&H{config['stack_top_limit']:X}"+'\r30 LOADM "BANK.BIN"\r40 OPEN "R",#1,"PROGRAM.DAT",256\r50 FIELD #1,255 AS A$,1 AS B$\r60 FOR I=1 TO '+str(len(padded)//256)+'\r70 GET #1,I\r80 V=VARPTR(A$):POKE &H26F0,PEEK(V+2):POKE &H26F1,PEEK(V+3)\r90 POKE &H26F2,&H'+format(start>>8,'X')+'+I-1:POKE &H26F3,0\r100 EXEC &H2500\r110 NEXT I:CLOSE #1\r120 EXEC &H'+format(entry,'X')+'\r130 POKE &H3E10,66\r').encode()
    files=[('PROGRAM.DAT',1,0,padded),('BANK.BIN',2,0,gate),('TEST.BAS',0,255,launcher)]
    image=disk_image(files);decoded=read_files(image)
    for name,kind,flag,data in files:
        if (decoded[name]['type'],decoded[name]['ascii'],decoded[name]['data'])!=(kind,flag,data):raise ValueError('all-RAM disk read-back mismatch')
    Path(disk).write_bytes(image)
    return dict(config,initialized_bytes=size,staged_bytes=len(padded),entry=entry)

def native(out):
    """Build ROM-safe low-memory firmware wrappers using the existing ABI."""
    from native_cc import compile_c,driver
    out=Path(out);out.mkdir(parents=True,exist_ok=True);objects=[]
    for name in ['std_banked.S','std_banked.c','basic_banked.c','basic_rom.S','critical.S','interrupts.S']:
        src=ROOT/'runtime'/name;obj=out/(src.name.replace('.','_')+'.o')
        if src.suffix=='.c':compile_c(driver('decb'),src,obj,'2',out/'native.log',extra_flags=['-Oz'])
        else:
            flags=[]
            if name=='basic_rom.S':
                for fn in ['putc','poll','joysticks','fp_from_i16','fp_to_i16','fp_binary','fp_unary']:
                    flags+=['-Dcoco_basic_'+fn+'=coco_rom_basic_'+fn]
            subprocess.run([str(driver('decb')),'-mcpu=mc6809',*flags,'-c',str(src),'-o',str(obj)],check=True,capture_output=True)
        objects.append(obj)
    return objects

def usage(mapfile,console=False, *, graphics=False):
    result=layout(console,graphics=graphics)
    for line in Path(mapfile).read_text().splitlines():
        parts=line.split()
        if '__bss_end' in parts and len(parts)>=5:
            end=int(parts[0],16);result.update(linked_application_end=end,
                linked_application_bytes=end-result['text_start'],unassigned_application_bytes=MAXIMUM-end)
        if '__std_bridge_end' in parts and len(parts)>=5:result['rom_gate_end']=int(parts[0],16)
    return result
