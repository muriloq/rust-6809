"""Lazy native archive of the same pinned pure-Rust math adapters used by std."""
import hashlib,json,os,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def build(sysroot,output):
    sysroot=Path(sysroot).resolve();out=Path(output).resolve();out.mkdir(parents=True,exist_ok=True)
    source=(ROOT/'runtime/std_decb/math.rs').read_text()
    source=source.replace('#[cfg_attr(not(target_os="os9"),unsafe(no_mangle))]','#[unsafe(no_mangle)]')
    for suffix,ty in (('', 'f64'),('f','f32')):
        old=f'pub fn lgamma{suffix}_r(x:{ty},sign:&mut i32)->{ty}{{let(value,s)=libm::lgamma{suffix}_r(x);*sign=s;value}}'
        new=f'#[unsafe(no_mangle)]pub unsafe extern "C" fn lgamma{suffix}_r(x:{ty},sign:*mut i32)->{ty}{{let(value,s)=libm::lgamma{suffix}_r(x);unsafe{{sign.write(s);}}value}}'
        if source.count(old)!=1:raise ValueError('math gamma adapter changed')
        source=source.replace(old,new)
    (out/'math.rs').write_text(source)
    (out/'lib.rs').write_text('''#![no_std]
#![feature(rustc_private)]
extern crate libm;
mod math;
#[panic_handler]
fn panic(info:&core::panic::PanicInfo)->!{
 unsafe extern "Rust"{fn __coco_std_math_panic(info:&core::panic::PanicInfo)->!;}
 unsafe{__coco_std_math_panic(info)}
}
''')
    lib=sysroot/'lib/rustlib/mc6809-unknown-os9/lib';archive=out/'libcoco_math.a'
    command=[ROOT/'build/rust/host/stage1/bin/rustc','-Zunstable-options','--edition=2024','--target',ROOT/'targets/mc6809-unknown-os9.json','--sysroot',sysroot,'--crate-name=coco_math','--crate-type=staticlib','-Cpanic=abort','-Copt-level=z','-Clto=fat','-Ccodegen-units=1','-Ldependency='+str(lib),'-Lnative='+str(lib),'--extern=libm='+str(lib/'liblibm.rlib'),'--emit=link,obj,asm,llvm-ir',out/'lib.rs','-o',archive]
    with (out/'compile.log').open('w') as log:
        log.write(repr(list(map(str,command)))+'\n');log.flush()
        subprocess.run(list(map(str,command)),stdout=log,stderr=subprocess.STDOUT,check=True,env=dict(os.environ,RUSTC_BOOTSTRAP='1'))
    # The emitted object is the post-LTO math/core object. Dependencies such
    # as compiler_builtins belong to the final program's existing runtime;
    # don't copy a second copy of those archives into this native library.
    archive.replace(out/'libcoco_math.full.a')
    subprocess.run([str(ROOT/'.sources/mc6809/bin/llvm-ar'),'rcs',str(archive),str(out/'libcoco_math.o')],check=True)
    (out/'build.json').write_text(json.dumps(dict(command=list(map(str,command)),archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (out/'math.rs',out/'lib.rs')}),indent=2)+'\n')
    return archive

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(__doc__);p.add_argument('--sysroot',type=Path,default=ROOT/'build/std-os9/sysroot');p.add_argument('--output',type=Path,required=True);a=p.parse_args();print(build(a.sysroot,a.output))
