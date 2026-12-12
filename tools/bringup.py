#!/usr/bin/env python3
"""Reproduce the isolated no_core constant-return Rust/DECB milestone."""
import json
import os
from pathlib import Path
import shutil
import sys

from smoke import ROOT, command, execute, pack_disk


def main():
    folder = ROOT / "build/bringup-constant"
    folder.mkdir(parents=True, exist_ok=True)
    source = ROOT / "tests/bringup/constant_no_core.rs"
    shutil.copyfile(source, folder / source.name)
    compiler = ROOT / "build/rust/host/stage1/bin/rustc"
    command([compiler, "-Zunstable-options", "--edition=2024", "--target", ROOT / "targets/mc6809-unknown-decb.json",
             "-Cpanic=abort", "--emit=obj,asm,llvm-ir", "--crate-name", "bringup", source, "--out-dir", folder],
            folder / "compile.log", "COMPILE_FAIL", env=dict(os.environ, RUSTC_BOOTSTRAP="1"))
    command([ROOT / ".sources/mc6809/bin/mc6809-decb-clang", "-O0", ROOT / "tests/adapters/transport.c",
             folder / "bringup.o", "-Wl,-Map=" + str(folder / "program.map"), "-o", folder / "test.bin"],
            folder / "link.log", "ASSEMBLE_OR_LINK_FAIL")
    pack_disk(folder / "test.bin", folder / "test.dsk")
    vectors = [dict(input=[0, 0, 0], expected=0x6809), dict(input=[65535, 1, 42], expected=0x6809)]
    result = execute(folder, vectors)
    (folder / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    success = all(r["verified"] for r in result)
    print(("PASS" if success else "FAIL"), "bringup_constant_no_core")
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
