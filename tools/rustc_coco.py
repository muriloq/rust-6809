#!/usr/bin/env python3
"""Cargo compiler dispatcher: host tools use bootstrap; MC6809 uses patched rustc."""
import os
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
args=sys.argv[1:]
is_coco=any('mc6809' in a for i,a in enumerate(args) if a.startswith('--target=') or (i and args[i-1]=='--target'))
compiler=root/('build/rust/host/stage1/bin/rustc' if is_coco else '.tools/bootstrap/bin/rustc')
os.execv(str(compiler),[str(compiler),*args])
