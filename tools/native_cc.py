"""Use pinned Clang as C frontend and the same patched LLVM backend as rustc.

The bundled compiler has a separate unpatched code generator. Keep LLVM IR,
assembly, and commands so native probes and C comparisons identify both stages.
"""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def compile_c(clang,source,output,level,log,os9=False):
    from smoke import command
    output=Path(output)
    ir=output.with_suffix('.ll')
    flags=['-mcpu=mc6809','-O'+str(level),'-ffunction-sections','-fdata-sections',
           '-Xclang','-target-feature','-Xclang','-static-stack']
    if not os9:flags+=['-fno-pic','-fno-pie']
    command([clang,*flags,'-emit-llvm','-S',source,'-o',ir],log,'COMPILE_FAIL')
    llc=ROOT/'build/llvm/bin/llc'
    backend=['-mcpu=mc6809','-O'+str(level),'-function-sections','-data-sections','-verify-machineinstrs',
             '-relocation-model='+('pic' if os9 else 'static')]
    command([llc,*backend,'-filetype=obj',ir,'-o',output],log,'COMPILE_FAIL')
    command([llc,*backend,'-filetype=asm',ir,'-o',output.with_suffix('.s')],log,'COMPILE_FAIL')
