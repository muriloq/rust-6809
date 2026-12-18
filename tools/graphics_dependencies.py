"""Build the independent graphics/video/console crates for direct-rustc users."""
from pathlib import Path
import os
import subprocess
ROOT=Path(__file__).resolve().parents[1]

def native_archive(out,platform):
    from native_cc import driver
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    obj=out/'graphics-kernels.o';archive=out/'libcoco_graphics.a'
    subprocess.run([str(driver(platform if platform=='os9'else'decb')),'-mcpu=mc6809','-c',str(ROOT/'crates/coco-graphics/native/kernels.S'),'-o',str(obj)],check=True,capture_output=True)
    subprocess.run([str(ROOT/'.sources/mc6809/bin/llvm-ar'),'rcs',str(archive),str(obj)],check=True,capture_output=True)
    return archive

def build(compiler,out,level,log,target_flags=(),env=None,console=True,features=('video','bitmap','fonts')):
    from smoke import command
    out=Path(out);deps=['-Ldependency='+str(out)]
    target=bool(target_flags)
    if target:
        triple=Path(target_flags[list(target_flags).index('--target')+1]).stem
        native_archive(out,'os9'if triple.endswith('os9')else'decb')
        deps+=['-Lnative='+str(out)]
    names=['coco_graphics','coco_video']+(['coco_console']if console else[])
    links=['--extern=coco_runtime='+str(out/'libcoco_runtime.rlib')]
    for name in names:
        opts=[]
        if name=='coco_graphics':opts=['--cfg','feature="fonts"'] if 'fonts'in features else[]
        if name=='coco_console':opts=[item for f in features for item in ['--cfg','feature="'+f+'"']]
        command([compiler,'--edition=2024','--crate-type=rlib','--crate-name='+name,'-Copt-level='+str('z' if target else level),'-Cembed-bitcode=yes',
                 *target_flags,*deps,*links,*opts,ROOT/'crates'/name.replace('_','-')/'src/lib.rs','--out-dir',out],log,'COMPILE_FAIL',env=env)
        links+=['--extern='+name+'='+str(out/('lib'+name+'.rlib'))]
    return [*deps,*links[1:]]
