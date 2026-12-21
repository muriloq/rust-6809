"""Private OS-9 console test media; never alters an installed source/boot image."""
import hashlib
import json
from pathlib import Path
import shutil
import shlex
import subprocess

from build_console_driver import build as build_sg
from os9 import PROFILES

ROOT=Path(__file__).resolve().parents[1]


def modules(data):
    result=[]; offset=0
    while offset<len(data):
        if data[offset:offset+2]!=b'\x87\xcd' or len(data)-offset<9:
            raise ValueError('invalid OS-9 boot module header')
        size=int.from_bytes(data[offset+2:offset+4],'big')
        name_offset=int.from_bytes(data[offset+4:offset+6],'big')
        if size<12 or offset+size>len(data) or not 9<=name_offset<size-3:
            raise ValueError('invalid OS-9 module bounds')
        module=data[offset:offset+size]; name=[]
        for byte in module[name_offset:size-3]:
            name.append(byte&127)
            if byte&128:break
        else:raise ValueError('unterminated OS-9 module name')
        result.append((bytes(name).decode('ascii'),module));offset+=size
    return result


def replace_modules(boot, replacements):
    for name,data in replacements.items():
        parsed=modules(data)
        if len(parsed)!=1 or parsed[0][0].lower()!=name.lower():
            raise ValueError('replacement must be exactly one matching OS-9 module')
    pending={name.lower():data for name,data in replacements.items()}
    result=[]
    for name,data in modules(boot):result.append(pending.pop(name.lower(),data))
    result.extend(pending.values())
    return b''.join(result)


def assemble_l2(output,name):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    (output/'defsfile').write_text('Level equ 2\n use os9.d\n use scf.d\n use rbf.d\n use coco.d\n')
    source=ROOT/'.sources/nitros9/level2/coco3/modules'/(name+'.asm')
    if name=='term_vdg':source=ROOT/'.sources/nitros9/level1/coco1/modules/term_vdg.asm'
    if name=='covdg':
        text=source.read_text()
        get='GetStat             ldx       PD.RGS,y'
        set_='SetStat             ldx       PD.RGS,y'
        if text.count(get)!=1 or text.count(set_)!=1 or text.count('                    emod')!=1:raise ValueError('CoVDG L2 anchors changed')
        text=text.replace(get,get+'\n                    cmpa      #$CC\n                    lbeq      ConsoleABI')
        text=text.replace(set_,set_+'\n                    cmpa      #$CC\n                    lbeq      ConsoleSG')
        extension=(ROOT/'runtime/console_sg12_sg24.inc').read_text()
        # No SG8/12/24 on CoCo3; reject their private mode requests.
        start=extension.index('                    cmpd      #2')
        end=extension.index('                    pshs      a',start)
        extension=extension[:start]+extension[end:]
        extension=extension.replace('<V.Rdy,u','<VD.Alpha,u').replace('<V.PIA1,u','<VD.TFlg1,u')
        text=text.replace('                    emod',extension+'\n                    emod')
        generated=output/'covdg-console.asm';generated.write_text(text);source=generated
    binary=output/name
    subprocess.run([str(ROOT/'.sources/lwtools/lwasm/lwasm'),'--6809','--format=os9','--no-warn=ifp1',
                    '--pragma=pcaspcr,nosymbolcase,condundefzero,undefextern,dollarnotlocal,noforwardrefmax',
                    '-I'+str(output),'-I'+str(ROOT/'.sources/nitros9/defs'),
                    '-I'+str(ROOT/'.sources/nitros9/level2/coco3/defs'),'-Dcoco3=1','-DH6309=0','-DCOCO2=1',
                    '--list='+str(output/(name+'.lst')),'--symbols','-o'+str(binary),str(source)],check=True)
    return binary


def prepare(profile,output, *, reject_alternate=False):
    if reject_alternate and profile != 'nitros9-l1':
        raise ValueError('palette fault fixture requires NitrOS-9 Level 1')
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
    source=ROOT/PROFILES[profile]['boot']
    disk=output/'boot.dsk'
    if disk.resolve()==source.resolve():raise ValueError('output must not replace the source boot image')
    utility=ROOT/'.sources/toolshed/build/unix/os9/os9'
    original=output/'OS9Boot.original'
    def run(*args):
        subprocess.run([str(utility),*map(str,args)],check=True,stdout=subprocess.DEVNULL)
    run('copy','-r',str(source)+',OS9Boot',original)
    if profile=='nitros9-l1':
        build_sg(output/'driver', reject_alternate=reject_alternate);replacement={'CoVDG':(output/'driver/covdg').read_bytes()}
    elif profile=='nitros9-l2':
        replacement={name:assemble_l2(output/'drivers',name).read_bytes()for name in ['covdg','v1']}
        replacement['Term']=assemble_l2(output/'drivers','term_vdg').read_bytes()
    else:raise ValueError('companion media supports NitrOS-9 L1/L2 only; use stock drivers on Tandy profiles')
    boot=original.read_bytes()
    if profile=='nitros9-l2':
        # PMODE buffers need an 8 KiB mapping in the system address space.
        # Keep this private test profile VDG-only; CoWin/GrfDrv can otherwise
        # occupy that last logical block even on a machine with free RAM.
        boot=b''.join(data for name,data in modules(boot) if name.lower()!='cowin')
    patched=output/'OS9Boot.console';patched.write_bytes(replace_modules(boot,replacement))
    # Allocate the enlarged OS9Boot before copying ordinary files. Replacing it
    # in an existing disk can fragment it and make a valid module unbootable.
    run('format','-q','-e','-t40','-ds','-dd','-4','-st18',disk)
    image=source.read_bytes()
    sectors=int.from_bytes(image[17:19],'big')
    heads=2 if image[16]&1 else 1
    start=34*heads*sectors*256
    track=image[start:start+18*256]
    if len(image)!=40*2*18*256 or sectors!=18 or heads!=2 or track[:2]!=b'OS':
        raise ValueError('expected pinned 40-track double-sided CoCo boot layout')
    kernel=output/'kerneltrack';kernel.write_bytes(track)
    run('gen',disk,'-b='+str(patched),'-t='+str(kernel))
    listing=subprocess.run([str(utility),'dsave',str(source)+',',str(disk)+','],check=True,capture_output=True,text=True).stdout
    for line in listing.splitlines():
        args=shlex.split(line)
        if not args:continue
        if args[0]!='os9' or args[1]not in ('copy','makdir'):raise ValueError('unexpected dsave operation')
        if args[1]=='copy' and args[2]==str(source)+',OS9Boot':continue
        run(*args[1:])
    evidence=dict(profile=profile,original_boot_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                  boot_sha256=hashlib.sha256(disk.read_bytes()).hexdigest(),
                  modules=[dict(name=name,bytes=len(data))for name,data in modules(patched.read_bytes())])
    (output/'media.json').write_text(json.dumps(evidence,indent=2)+'\n')
    return disk


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(__doc__);p.add_argument('--profile',choices=['nitros9-l1','nitros9-l2'],required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--reject-alternate-palette',action='store_true',help='test media only: reject alternate bitmap SetStat')
    a=p.parse_args();print(prepare(a.profile,a.output,reject_alternate=a.reject_alternate_palette))
