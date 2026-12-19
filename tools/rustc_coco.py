#!/usr/bin/env python3
"""Cargo compiler dispatcher: host tools use bootstrap; MC6809 uses patched rustc."""
import os
import re
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
args=sys.argv[1:]
is_coco=any('mc6809' in a for i,a in enumerate(args) if a.startswith('--target=') or (i and args[i-1]=='--target'))
# The experimental std feature is a library feature: a genuinely no_std crate
# cannot name it because it does not load std's feature table.
if is_coco and '-Zcrate-attr=feature(std_decb)' in args:
    source=next((Path(a)for a in args if a.endswith('.rs')and Path(a).is_file()),None)
    if source is not None:
        header=source.read_text()
        std_enabled=any(a in ('feature="std"','feature="use_std"')for a in args)
        no_std=bool(re.search(r'#!\[\s*no_std\s*\]',header))
        no_std|=not std_enabled and bool(re.search(r'#!\[cfg_attr\(not\(feature\s*=\s*"(?:use_)?std"\),\s*no_std\)',header))
        if no_std:args.remove('-Zcrate-attr=feature(std_decb)')
if is_coco and '--crate-name' in args and args[args.index('--crate-name')+1]=='libm':
    # Cargo otherwise compiles an unused x86 runtime detector requiring
    # AtomicU32 on DECB's 16-bit-atomic target. Match build_std's build-copy fix.
    from libm_compat import prepare
    out=Path(args[args.index('--out-dir')+1])
    original=root/'crates/coco-runtime/vendor/libm/src/lib.rs'
    for i,arg in enumerate(args):
        if Path(arg).resolve()==original:
            args[i]=str(prepare(out/'libm-coco-source'))
            break
compiler=root/('build/rust/host/stage1/bin/rustc' if is_coco else '.tools/bootstrap/bin/rustc')
os.execv(str(compiler),[str(compiler),*args])
