#!/usr/bin/env python3
"""Cargo compiler dispatcher: host tools use bootstrap; MC6809 uses patched rustc."""
import os
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
args=sys.argv[1:]
is_coco=any('mc6809' in a for i,a in enumerate(args) if a.startswith('--target=') or (i and args[i-1]=='--target'))
if is_coco and '--crate-name' in args and args[args.index('--crate-name')+1]=='libm':
    # Cargo otherwise compiles an unused x86 runtime detector requiring
    # AtomicU32 on DECB's 16-bit-atomic target. Match build_std's build-copy fix.
    from libm_compat import prepare
    out=Path(args[args.index('--out-dir')+1])
    original=root/'.sources/rust/library/compiler-builtins/libm/src/lib.rs'
    for i,arg in enumerate(args):
        if Path(arg).resolve()==original:
            args[i]=str(prepare(out/'libm-coco-source'))
            break
compiler=root/('build/rust/host/stage1/bin/rustc' if is_coco else '.tools/bootstrap/bin/rustc')
os.execv(str(compiler),[str(compiler),*args])
