#!/usr/bin/env python3
"""Focused backend-interface tests against actual rustc output, without snapshots."""
import json
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def compact_std_debug(compiler, target, folder, env):
    """Check real DefId-based optimization policy, including local generics."""
    reports = []
    for level, enabled in [('0', False), ('0', True), ('2', True)]:
        out = folder / ('compact-debug-O' + level + ('-enabled' if enabled else '-plain'))
        out.mkdir(exist_ok=True)
        cmd = [str(compiler), '-Zunstable-options', '--edition=2024', '--crate-type=lib',
               '--crate-name=debug_profile', '--target', str(target), '--sysroot', str(ROOT/'build/sysroot'),
               '-Cpanic=abort', '-Copt-level='+level,
               '--emit=llvm-ir,obj,asm', '--out-dir', str(out), str(ROOT/'tests/compiler/compact-std-debug.rs')]
        if enabled: cmd.append('-Zmc6809-compact-std')
        with (out/'compile.log').open('w') as log:
            subprocess.run(cmd, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
        ir = (out/'debug_profile.ll').read_text()
        attributes = {n: value for n,value in re.findall(r'^attributes #(\d+) = \{([^\n]*)\}', ir, re.M)}
        definitions = {name: (attributes[group], body) for name,group,body in re.findall(
            r'^define[^\n]*?@("[^"\n]+"|[^ (]+)\([^\n]*#(\d+)[^\n]*\{\n(.*?)^\}', ir, re.M|re.S)}
        protected = enabled and level == '0'
        for name in ['debug_application', 'debug_dependency', 'debug_explicit_size']:
            attr, body = definitions[name]
            assert ('optnone' in attr) == protected, (name, attr)
            if protected:
                assert 'noinline' in attr and 'minsize' not in attr and 'optsize' not in attr, (name,attr)
        if protected:
            local_generics = [a for n,(a,b) in definitions.items() if 'local_generic' in n]
            assert local_generics and all('optnone' in a and 'noinline' in a and 'alwaysinline' not in a for a in local_generics)
            assert any('minsize' in a and 'optnone' not in a for n,(a,b) in definitions.items()), 'no optimized upstream generic'
            assert 'call ' in definitions['debug_application'][1], 'local generic call disappeared'
        reports.append(dict(opt=level, compact_std=enabled, application_optnone=protected))
    (folder/'compact-debug-checks.json').write_text(json.dumps(reports,indent=2)+'\n')


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "build/backend-tests")
    folder = parser.parse_args().output.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    from test_compiler_fences import check as compiler_fences
    compiler_fences(folder / 'compiler-fences')
    from test_critical_types import check as critical_types
    critical_types(folder / 'critical-types')
    bounds = subprocess.run([str(ROOT / 'tools/mc6809-decb-clang'), '-mcpu=mc6809',
                             str(ROOT / 'tests/compiler/decb-bss.S'), '-o', str(folder / 'overflow.bin')],
                            capture_output=True, text=True)
    (folder / 'decb-bss.log').write_text(bounds.stdout + bounds.stderr)
    assert bounds.returncode != 0 and 'DECB BSS exceeds writable CoCo RAM' in bounds.stderr, 'missing DECB BSS limit'
    subprocess.run([str(ROOT / ".tools/bootstrap/bin/rustc"), "--edition=2024", "--test", "-Copt-level=2",
                    str(ROOT / "tests/compiler/int128-host.rs"), "-o", str(folder / "int128-host")], check=True)
    subprocess.run([str(folder / "int128-host")], check=True, timeout=30)
    # Check the oracle-quality property independently of the copy operation.
    # A page-periodic fill must fail this permanent regression.
    subprocess.run([str(ROOT / ".tools/bootstrap/bin/rustc"), "--edition=2024", "-Copt-level=2",
                    str(ROOT / "tests/compiler/page-pattern.rs"), "-o", str(folder / "page-pattern-host")], check=True)
    subprocess.run([str(folder / "page-pattern-host")], check=True, timeout=10)
    subprocess.run([str(ROOT / ".tools/bootstrap/bin/rustc"), "--edition=2024", "--test",
                    str(ROOT / "tests/compiler/stdin-policy.rs"), "-o", str(folder / "stdin-policy")], check=True)
    subprocess.run([str(folder / "stdin-policy")], check=True)
    compiler = ROOT / "build/rust/host/stage1/bin/rustc"
    target = ROOT / "targets/mc6809-unknown-decb.json"
    env = dict(os.environ, RUSTC_BOOTSTRAP="1")
    compact_std_debug(compiler, target, folder, env)
    for level in ["0", "2"]:
        # Regression for LLVM GlobalISel's i4 switch-table shift count,
        # produced by Result discriminant matches at O2.
        subprocess.run([str(ROOT / "build/llvm/bin/llc"), "-global-isel=1", "-mcpu=mc6809",
                        "-O" + level, "-verify-machineinstrs", "-filetype=obj",
                        str(ROOT / "tests/compiler/shift-amount-i4.ll"),
                        "-o", str(folder / ("shift-amount-i4-O" + level + ".o"))], check=True)
        orphan = folder / ("static-unreachable-O" + level)
        subprocess.run([str(ROOT / "build/llvm/bin/llc"), "-mcpu=mc6809", "-O" + level,
                        "-mattr=+static-stack", "-verify-machineinstrs", "-filetype=asm",
                        str(ROOT / "tests/compiler/static-stack-unreachable.ll"), "-o", str(orphan.with_suffix('.s'))], check=True)
        if level == "0":
            assert "unreachable_leaf_sstk" in orphan.with_suffix('.s').read_text(), "static-stack was disabled instead of resolving its operands"
        subprocess.run([str(ROOT / ".sources/mc6809/bin/mc6809-decb-clang"), "-mcpu=mc6809", "-c",
                        str(orphan.with_suffix('.s')), "-o", str(orphan.with_suffix('.o'))], check=True)
        subprocess.run([str(ROOT / "build/llvm/bin/llc"), "-mcpu=mc6809", "-O" + level, "-verify-machineinstrs",
                        "-trap-unreachable", "-filetype=obj", str(ROOT / "tests/compiler/trap.ll"),
                        "-o", str(folder / ("trap-O" + level + ".o"))], check=True)
        subprocess.run([str(ROOT / "build/llvm/bin/llc"), "-mcpu=mc6809", "-O" + level, "-verify-machineinstrs",
                        "-filetype=obj", str(ROOT / "tests/compiler/int128.ll"),
                        "-o", str(folder / ("int128-O" + level + ".o"))], check=True)
        subprocess.run([str(ROOT / "build/llvm/bin/llc"), "-mcpu=mc6809", "-O" + level, "-verify-machineinstrs",
                        "-filetype=obj", str(ROOT / "tests/compiler/odd-shift.ll"),
                        "-o", str(folder / ("odd-shift-O" + level + ".o"))], check=True)
        wide = folder / ("f128-O" + level)
        wide.mkdir(exist_ok=True)
        subprocess.run([str(compiler), "-Zunstable-options", "--edition=2024", "--target", str(target),
                        "--sysroot", str(ROOT / "build/sysroot"), "-Cpanic=abort", "-Copt-level=" + level,
                        "--emit=obj,asm,llvm-ir", "--out-dir", str(wide), str(ROOT / "tests/compiler/f128.rs")], check=True, env=env)
        wide_ir = (wide / "f128.ll").read_text()
        wide_asm = (wide / "f128.s").read_text()
        for op in ["add", "sub", "mul", "div"]:
            assert "f" + op + " fp128" in wide_ir
            assert "__rust6809_f128_" + op in wide_asm
        subprocess.run([str(ROOT / "build/llvm/bin/llc"), "-mcpu=mc6809", "-O" + level,
                        "-verify-machineinstrs", "-filetype=obj", str(wide / "f128.ll"),
                        "-o", str(wide / "verified.o")], check=True)
    for level in ["0", "2"]:
        subprocess.run([str(ROOT / "build/llvm/bin/llc"), "-mcpu=mc6809", "-O" + level, "-verify-machineinstrs",
                        "-filetype=obj", str(ROOT / "tests/compiler/aligned-call.ll"),
                        "-o", str(folder / ("aligned-call-O" + level + ".o"))], check=True)
        subprocess.run([str(ROOT / "build/llvm/bin/llc"), "-mcpu=mc6809", "-O" + level, "-verify-machineinstrs",
                        "-filetype=obj", str(ROOT / "tests/compiler/os9-single-index.ll"),
                        "-o", str(folder / ("os9-single-index-O" + level + ".o"))], check=True)
    # Loaded pointer comparisons in aligned OS-9 frames must not require
    # two INDEX16 registers: U is data, Y is the frame, leaving only X.
    aligned_compare = (ROOT / "tests/compiler/os9-aligned-loaded-compare.ll").read_text()
    for level in ("0", "2"):
        for predicate in ("eq", "ne", "ult", "ule", "ugt", "uge"):
            source = folder / ("os9-aligned-loaded-" + predicate + ".ll")
            source.write_text(aligned_compare.replace("icmp eq ptr", "icmp " + predicate + " ptr"))
            subprocess.run([str(ROOT / "build/llvm/bin/llc"), "-mcpu=mc6809", "-O" + level,
                            "-mc6809-os9-split-regalloc", "-verify-machineinstrs", "-filetype=obj",
                            str(source), "-o", str(folder / ("os9-aligned-loaded-" + predicate + "-O" + level + ".o"))], check=True)
    for level in ("0", "2"):
        subprocess.run([str(ROOT / "build/llvm/bin/llc"), "-mcpu=mc6809", "-O" + level,
                        "-mc6809-os9-split-regalloc", "-verify-machineinstrs", "-filetype=obj",
                        str(ROOT / "tests/compiler/os9-aligned-register-compare.ll"),
                        "-o", str(folder / ("os9-aligned-register-O" + level + ".o"))], check=True)
    branch_mir = folder / "os9-same-destination-after.mir"
    subprocess.run([str(ROOT / "build/llvm/bin/llc"), "-mcpu=mc6809",
                    "-run-pass=mc6809-final-lowering,branch-relaxation", "-verify-machineinstrs",
                    str(ROOT / "tests/compiler/os9-same-destination-branches.mir"),
                    "-o", str(branch_mir)], check=True)
    # Structural oracle: both outcomes need only one branch, with a valid CFG.
    branch_text = branch_mir.read_text()
    assert "Bbc_OnlyZ" not in branch_text and "LBRAlb" in branch_text
    # The supported OS-9 policy uses the conservative basic allocator. This
    # join keeps a pointer live across an address calculation and a call.
    for level in ("0", "2"):
        subprocess.run([str(ROOT / "build/llvm/bin/llc"), "-mcpu=mc6809", "-O" + level,
                        "-mc6809-os9-split-regalloc", "-verify-machineinstrs", "-filetype=obj",
                        str(ROOT / "tests/compiler/os9-pointer-live-spill.ll"),
                        "-o", str(folder / ("os9-pointer-live-O" + level + ".o"))], check=True)
    # The OS-9 pointer spill must commute the predicate when folding the
    # left operand. Compile all unsigned pointer predicates at O0 and O2.
    pointer_ir = (ROOT / "tests/compiler/os9-pointer-compare-spill.ll").read_text()
    for predicate in ("eq", "ne", "ult", "ule", "ugt", "uge"):
        probe = folder / ("os9-pointer-" + predicate + ".ll")
        probe.write_text(pointer_ir.replace("icmp eq ptr", "icmp " + predicate + " ptr"))
        for level in ("0", "2"):
            subprocess.run([str(ROOT / "build/llvm/bin/llc"), "-mcpu=mc6809", "-O" + level,
                            "-verify-machineinstrs", "-filetype=obj", str(probe),
                            "-o", str(folder / ("os9-pointer-" + predicate + "-O" + level + ".o"))], check=True)
    subprocess.run([str(ROOT / "build/llvm/bin/llc"), "-mtriple=mc6809-unknown-decb", "-mcpu=mc6809", "-O0",
                    "-filetype=obj", str(ROOT / "tests/compiler/odd-width.ll"), "-o", str(folder / "odd-width.o")], check=True)
    subprocess.run([str(compiler), "-Zunstable-options", "--edition=2024", "--target", str(target), "--sysroot", str(ROOT / "build/sysroot"),
                    "-Cpanic=abort", "-Copt-level=0", "--emit=obj,asm,llvm-ir", "--out-dir", str(folder),
                    str(ROOT / "tests/compiler/probe.rs")], check=True, env=env)
    # Permanent probes for saturating float casts and truncating word stores.
    for level in ("0", "2"):
        subprocess.run([str(ROOT / "build/llvm/bin/llc"), "-mtriple=mc6809-unknown-decb", "-mcpu=mc6809",
                        "-O" + level, "-filetype=obj", str(ROOT / "tests/compiler/fp-cast-saturate.ll"),
                        "-o", str(folder / ("fp-cast-saturate-O" + level + ".o"))], check=True)
    cfg = subprocess.check_output([str(compiler), "-Zunstable-options", "--target", str(ROOT / "targets/mc6809-unknown-decb.json"), "--print=cfg"],env=env,text=True)
    assert "target_has_reliable_f16" not in cfg and "target_has_reliable_f128" not in cfg, cfg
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
    inline_asm = folder / "inline-asm-nop.rs"
    inline_asm.write_text('''#![no_std]
#![feature(asm_experimental_arch)]
#[unsafe(no_mangle)]
pub unsafe extern "C" fn inline_asm_nop(value: u16) -> u16 {
    unsafe { core::arch::asm!("nop"); }
    value
}
''')
    for level in ("0", "2"):
        subprocess.run([str(compiler), "-Zunstable-options", "--edition=2024", "--crate-type=lib", "--target", str(target),
                        "--sysroot", str(ROOT / "build/sysroot"), "-Cpanic=abort", "-Copt-level=" + level,
                        "--emit=obj,asm,llvm-ir", "--out-dir", str(folder), str(inline_asm)],
                       env=env, check=True)
        inline_ir = (folder / "inline-asm-nop.ll").read_text()
        inline_text = (folder / "inline-asm-nop.s").read_text()
        assert re.search(r'asm sideeffect(?: alignstack)? "nop"', inline_ir) and "~{cc}" in inline_ir, inline_ir
        assert re.search(r'^\s*nop\s*$', inline_text, re.M), inline_text
        subprocess.run([str(ROOT / ".sources/mc6809/bin/mc6809-decb-clang"), "-mcpu=mc6809", "-c",
                        str(folder / "inline-asm-nop.s"), "-o", str(folder / ("inline-asm-nop-O" + level + ".o"))], check=True)
    register_asm = folder / "inline-asm-reg.rs"
    register_asm.write_text('''#![no_std]
#![feature(asm_experimental_arch)]
#[unsafe(no_mangle)]
pub unsafe extern "C" fn inline_asm_reg(mut value: u16) -> u16 {
    unsafe { core::arch::asm!("tfr {0}, {0}", inout(reg) value); }
    value
}
''')
    for level in ("0", "2"):
        subprocess.run([str(compiler), "-Zunstable-options", "--edition=2024", "--crate-type=lib", "--target", str(target),
                        "--sysroot", str(ROOT / "build/sysroot"), "-Cpanic=abort", "-Copt-level=" + level,
                        "--emit=obj,asm,llvm-ir", "--out-dir", str(folder), str(register_asm)],
                       env=env, check=True)
        register_text = (folder / "inline-asm-reg.s").read_text()
        assert re.search(r'^\s*tfr\s+[^,]+,\s*[^,]+\s*$', register_text, re.M), register_text
        subprocess.run([str(ROOT / ".sources/mc6809/bin/mc6809-decb-clang"), "-mcpu=mc6809", "-c",
                        str(folder / "inline-asm-reg.s"), "-o", str(folder / ("inline-asm-reg-O" + level + ".o"))], check=True)
    explicit = folder / "inline-asm-explicit.rs"
    explicit.write_text('''#![no_std]
#![feature(asm_experimental_arch)]
#[unsafe(no_mangle)]
pub unsafe extern "C" fn inline_asm_explicit(mut value: u8) -> u8 {
    unsafe { core::arch::asm!("inca", inout("a") value, options(nomem, nostack)); }
    value
}
''')
    for level in ("0", "2"):
        subprocess.run([str(compiler), "-Zunstable-options", "--edition=2024", "--crate-type=lib", "--target", str(target),
                        "--sysroot", str(ROOT / "build/sysroot"), "-Cpanic=abort", "-Copt-level=" + level,
                        "--emit=obj,asm,llvm-ir", "--out-dir", str(folder), str(explicit)], env=env, check=True)
        explicit_ir = (folder / "inline-asm-explicit.ll").read_text()
        assert "{a}" in explicit_ir and "~{cc}" in explicit_ir, explicit_ir
    unsupported = folder / "inline-asm-reserved.rs"
    unsupported.write_text('''#![no_std]
#![feature(asm_experimental_arch)]
#[unsafe(no_mangle)]
pub unsafe fn unsupported(value: u16) { unsafe { core::arch::asm!("", in("s") value); } }
''')
    diagnostic = subprocess.run([str(compiler), "-Zunstable-options", "--edition=2024", "--crate-type=lib", "--target", str(target),
                                 "--sysroot", str(ROOT / "build/sysroot"), "-Cpanic=abort", str(unsupported),
                                 "--out-dir", str(folder)], env=env, capture_output=True, text=True)
    (folder / "inline-asm-reserved.log").write_text(diagnostic.stdout + diagnostic.stderr)
    assert diagnostic.returncode != 0 and "stack pointer" in diagnostic.stderr, "reserved asm register diagnostic"
    print("PASS backend layout, C ABI lowering, runtime addition, pointer width, static byte order, 6809 instruction subset")


if __name__ == "__main__":
    main()
