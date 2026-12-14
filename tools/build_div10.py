"""Derive a native archive without modifying the pinned SDK archive.

The original member exports several signed/unsigned helpers together. Rename
only its quotient symbol, preserving its other functions and internal references,
then add the divisor-ten dispatch. No arithmetic implementation is discarded.
"""
import hashlib
from pathlib import Path
import shutil
import subprocess
from native_cc import driver
ROOT=Path(__file__).resolve().parents[1]


def build(destination, platform):
    destination=Path(destination);destination.mkdir(parents=True,exist_ok=True)
    triple='mc6809-unknown-os9' if platform=='os9' else 'mc6809-unknown-unknown'
    original=ROOT/'.sources/mc6809/lib/clang/24/lib'/triple/'libclang_rt.builtins.a'
    source=ROOT/'runtime/udivdi10.S';archive=destination/'libclang_rt.builtins.a'
    objcopy=ROOT/'.sources/mc6809/bin/llvm-objcopy';ar=ROOT/'.sources/mc6809/bin/llvm-ar'
    inputs=[original,source,Path(__file__),objcopy,ar,Path(driver(platform)),ROOT/'tools/clang_coco.py',ROOT/'build/llvm/bin/clang',ROOT/'build/llvm/lib/libLLVM.so.24.0git']
    digest=hashlib.sha256(b''.join(hashlib.sha256(p.read_bytes()).digest() for p in inputs)).hexdigest()
    stamp=destination/'div10.fingerprint'
    if archive.exists() and stamp.exists() and stamp.read_text()==digest:return archive
    member='udivmoddi4.S.obj'
    members=subprocess.check_output([ar,'t',original],text=True).splitlines()
    if members.count(member)!=1:raise RuntimeError('pinned division archive member changed')
    extracted=destination/member
    extracted.write_bytes(subprocess.check_output([ar,'p',original,member]))
    subprocess.run([objcopy,'--redefine-sym=__udivdi3=__coco_generic_udivdi3',extracted],check=True)
    helper=destination/'coco_udivdi10.o'
    subprocess.run([driver(platform),'-mcpu=mc6809','-c',source,'-o',helper],check=True)
    shutil.copyfile(original,archive)
    subprocess.run([ar,'rcs',archive,extracted,helper],check=True)
    stamp.write_text(digest)
    return archive
