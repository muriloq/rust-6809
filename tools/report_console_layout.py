#!/usr/bin/env python3
"""Measure console state sizes using target LLVM IR, without host-width guesses."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from smoke import ROOT


def report(artifacts,output):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True);rows=[]
    common=dict(cell='Cell',style='Style',font="font::Font<'static>",framebuffer="display::Framebuffer<'static,'static>",
                cell_display="display::CellDisplay<'static>",terminal_cells="Terminal<'static,display::CellDisplay<'static>>",
                terminal_framebuffer="Terminal<'static,display::Framebuffer<'static,'static>>",keyboard='Keyboard<NoInput>')
    for target,library,platform in [
        ('decb',Path(artifacts)/'decb/decb/console_terminal/O2',dict(hdb_display="coco_video::hdb::HdbDisplay<'static>",firmware_input="platform::FirmwareInput<'static>")),
        ('os9',Path(artifacts)/'os9-core/nitros9-l2/console_terminal/O2',dict(os9_display="coco_video::os9::Os9Display",os9_input='platform::Os9Input')),
    ]:
        types=dict(common,**platform)
        source=output/(target+'.rs')
        source.write_text('#![no_std]\nuse coco_console::*;\n'+''.join(
            '#[unsafe(no_mangle)]pub extern "C" fn console_size_'+name+'()->u16{core::mem::size_of::<'+ty+'>()as u16}\n'for name,ty in types.items()))
        ir=output/(target+'.ll')
        command=[ROOT/'build/rust/host/stage1/bin/rustc','-Zunstable-options','--edition=2024','--crate-type=rlib','--emit=llvm-ir','-Copt-level=2','-Cpanic=abort',
                 '--target',ROOT/'targets'/('mc6809-unknown-'+target+'.json'),'--sysroot',ROOT/'build/sysroot',
                 '--extern=coco_runtime='+str(library/'libcoco_runtime.rlib'),'--extern=coco_console='+str(library/'libcoco_console.rlib'),'--extern=coco_video='+str(library/'libcoco_video.rlib'),'-Ldependency='+str(library),source,'-o',ir]
        subprocess.run(list(map(str,command)),check=True)
        text=ir.read_text();sizes={}
        for name in types:
            match=re.search(r'define\b[^@]*@console_size_'+name+r'\(\)[^{]*\{[^}]*ret i16 (\d+)',text,re.S)
            if not match:raise RuntimeError('cannot read target size for '+name)
            sizes[name]=int(match[1])
        rows.append(dict(target=target,sizes_bytes=sizes,library_sha256=hashlib.sha256((library/'libcoco_runtime.rlib').read_bytes()).hexdigest()))
    (output/'layout.json').write_text(json.dumps(dict(pointer_bits=16,measured_from='target LLVM IR constants',stack_peak='NOT_MEASURED',results=rows),indent=2)+'\n')
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser(__doc__);p.add_argument('--artifacts',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();print(json.dumps(report(a.artifacts,a.output),indent=2))
