#!/usr/bin/env python3
"""Run locally built patched Clang with the existing pinned platform runtimes."""
import os
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
name=Path(sys.argv[0]).name
platform='os9' if 'os9' in name else 'decb' if 'decb' in name else 'unknown'
clang=root/'build/llvm/bin/clang'
if not clang.exists():raise SystemExit('patched Clang is missing: run python3 tools/build.py')
resource=root/'.sources/mc6809/lib/clang/24'
args=['--target=mc6809-unknown-'+platform,'-resource-dir='+str(resource),
      '--sysroot='+str(root/'.sources/mc6809/lib/clang-runtimes'/('mc6809-unknown-'+platform)),
      '-B'+str(root/'.sources/mc6809/bin'),*sys.argv[1:]]
if platform=='decb':args.insert(0,'-DCOCO_DECB=1')
if platform=='os9' and not any(a in sys.argv[1:] for a in ['-c','-S','-E','-fsyntax-only','--version']):
    # Reuse the std port's narrow SDK-script corrections for native/no_std
    # links too: aligned BSS and valid relocations for empty constructor tables.
    explicit=any(a=='-T' or a.startswith('-T') or a.startswith('-Wl,-T') or '--script' in a for a in sys.argv[1:])
    if not explicit:
        from os9_std_link import corrected_script
        argv=sys.argv[1:];output=Path(argv[argv.index('-o')+1]) if '-o' in argv else Path('a.out')
        output.parent.mkdir(parents=True,exist_ok=True)
        script=output.with_name(output.name+'.os9.lds')
        script.write_text(corrected_script((resource/'lib/mc6809-unknown-os9/mc6809-os9.lds').read_text()))
        args.append('-T'+str(script))
if platform=='decb' and not any(a in sys.argv[1:] for a in ['-c','-S','-E','-fsyntax-only','--version']):
    # Keep the upstream envelope/CRT/script. Only add its missing BSS bound;
    # file-size validation cannot see NOLOAD sections above BASIC's ROM edge.
    banked=any(str(root/'runtime/decb-std-banked.ld') in a for a in args)
    args.append('-Wl,-T,'+str(root/('runtime/decb-bank-bounds.ld' if banked else 'runtime/decb-bounds.ld')))
os.execv(str(clang),[str(clang),*args])
