#!/usr/bin/env python3
"""Focused backend-interface tests against actual rustc output, without snapshots."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    folder = ROOT / "build/backend-tests"
    folder.mkdir(parents=True, exist_ok=True)
    # Check the oracle-quality property independently of the copy operation.
    # A page-periodic fill must fail this permanent regression.
    subprocess.run([str(ROOT / ".tools/bootstrap/bin/rustc"), "--edition=2024", "-Copt-level=2",
                    str(ROOT / "tests/compiler/page-pattern.rs"), "-o", str(folder / "page-pattern-host")], check=True)
    subprocess.run([str(folder / "page-pattern-host")], check=True, timeout=10)
    compiler = ROOT / "build/rust/host/stage1/bin/rustc"
    target = ROOT / "targets/mc6809-unknown-decb.json"
    env = dict(os.environ, RUSTC_BOOTSTRAP="1")
    for level in ["0", "2"]:
        subprocess.run([str(ROOT / "build/llvm/bin/llc"), "-mcpu=mc6809", "-O" + level, "-verify-machineinstrs",
                        "-filetype=obj", str(ROOT / "tests/compiler/os9-single-index.ll"),
                        "-o", str(folder / ("os9-single-index-O" + level + ".o"))], check=True)
    subprocess.run([str(ROOT / "build/llvm/bin/llc"), "-mtriple=mc6809-unknown-decb", "-mcpu=mc6809", "-O0",
                    "-filetype=obj", str(ROOT / "tests/compiler/odd-width.ll"), "-o", str(folder / "odd-width.o")], check=True)
    subprocess.run([str(compiler), "-Zunstable-options", "--edition=2024", "--target", str(target), "--sysroot", str(ROOT / "build/sysroot"),
                    "-Cpanic=abort", "-Copt-level=0", "--emit=obj,asm,llvm-ir", "--out-dir", str(folder),
                    str(ROOT / "tests/compiler/probe.rs")], check=True, env=env)
    ir = (folder / "probe.ll").read_text()
    asm = (folder / "probe.s").read_text()
    subprocess.run([str(ROOT / ".sources/mc6809/bin/mc6809-decb-clang"), "-mcpu=mc6809", "-c",
                    str(folder / "probe.s"), "-o", str(folder / "reassembled.o")], check=True)
    layout = json.loads(target.read_text())["data-layout"]
    assert f'target datalayout = "{layout}"' in ir, "LLVM/Rust layout mismatch"
    signatures = {name: re.search(r'^define[^\n]*@' + name + r'\([^\n]*', ir, re.M).group() for name in ["argument8", "aggregate", "add16", "address", "forced_indirect"]}
    assert "i8" in signatures["argument8"] and "zeroext" in signatures["argument8"], signatures
    assert "sret(" in signatures["aggregate"], signatures
    assert "byval(" in signatures["aggregate"], signatures
    assert "ptr" in signatures["forced_indirect"] and "byval(" not in signatures["forced_indirect"], signatures
    assert "i16" in signatures["address"], signatures
    assert "ptrtoint ptr" in ir and "to i16" in ir, "pointer width"
    assert re.search(r'\badd i16\b', ir), "runtime integer addition was eliminated"
    assert not re.search(r'^\s*(?:ldq|stq|ldw|stw|tfm|addr|subr|divd|divq|muld)\b', asm, re.M), "6309 instruction"
    dump = subprocess.check_output([str(ROOT / ".sources/mc6809/bin/mc6809-objdump"), "-s", str(folder / "probe.o")], text=True)
    assert "12345678" in dump, "big-endian static initializer"
    assert "02040102" in dump, "C int/long/char/pointer mapping"
    (folder / "checks.json").write_text(json.dumps(signatures, indent=2) + "\n")
    unsupported = folder / "unsupported.rs"
    unsupported.write_text('#![no_std]\n#[unsafe(no_mangle)] pub fn unsupported() { unsafe { core::arch::asm!("nop"); } }\n')
    diagnostic = subprocess.run([str(compiler), "-Zunstable-options", "--edition=2024", "--crate-type=lib", "--target", str(target),
                                 "--sysroot", str(ROOT / "build/sysroot"), "-Cpanic=abort", str(unsupported),
                                 "--out-dir", str(folder)], env=env, capture_output=True, text=True)
    (folder / "unsupported.log").write_text(diagnostic.stdout + diagnostic.stderr)
    assert diagnostic.returncode != 0 and "inline assembly" in diagnostic.stderr, "unsupported asm diagnostic"
    print("PASS backend layout, C ABI lowering, runtime addition, pointer width, static byte order, 6809 instruction subset")


if __name__ == "__main__":
    main()
