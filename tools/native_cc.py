"""Use locally built patched Clang, preserving IR and assembly for review.

Until local Clang is built, the pinned release frontend feeds patched llc.
"""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def driver(platform='rom'):
    name={'rom':'mc6809-clang','decb':'mc6809-decb-clang','os9':'mc6809-os9-clang'}[platform]
    return ROOT/('tools' if (ROOT/'build/llvm/bin/clang').exists() else '.sources/mc6809/bin')/name


def compile_c(clang,source,output,level,log,os9=False,extra_flags=()):
    from smoke import command
    output=Path(output)
    ir=output.with_suffix('.ll')
    flags=['-mcpu=mc6809','-O'+str(level),'-ffunction-sections','-fdata-sections',
           '-Xclang','-target-feature','-Xclang','-static-stack']
    if not os9:flags+=['-fno-pic','-fno-pie']
    flags+=list(extra_flags)
    if (ROOT/'build/llvm/bin/clang').exists():
        local=driver('os9' if os9 else 'decb' if 'decb' in Path(clang).name else 'rom')
        command([local,*flags,'-emit-llvm','-S',source,'-o',ir],log,'COMPILE_FAIL')
        command([local,*flags,'-mllvm','-verify-machineinstrs','-c',source,'-o',output],log,'COMPILE_FAIL')
        command([local,*flags,'-mllvm','-verify-machineinstrs','-S',source,'-o',output.with_suffix('.s')],log,'COMPILE_FAIL')
        return
    command([clang,*flags,'-emit-llvm','-S',source,'-o',ir],log,'COMPILE_FAIL')
    llc=ROOT/'build/llvm/bin/llc'
    backend=['-mcpu=mc6809','-O'+str(level),'-function-sections','-data-sections','-verify-machineinstrs',
             '-relocation-model='+('pic' if os9 else 'static')]
    command([llc,*backend,'-filetype=obj',ir,'-o',output],log,'COMPILE_FAIL')
    command([llc,*backend,'-filetype=asm',ir,'-o',output.with_suffix('.s')],log,'COMPILE_FAIL')
