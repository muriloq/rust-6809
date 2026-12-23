#!/usr/bin/env python3
"""Compile, reject invalid contracts, and optionally execute MC6809 Rust asm."""
import argparse
import concurrent.futures
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
COMPILER = ROOT / "build/rust/host/stage1/bin/rustc"
TARGETS = ["none", "decb", "os9"]
LEVELS = ["0", "1", "2", "3", "s", "z"]
HEADER = '#![no_std]\n#![feature(asm_experimental_arch, asm_goto_with_outputs)]\nuse core::arch::asm;\n'


def invoke(command, log, *, success=True):
    result = subprocess.run([str(x) for x in command], cwd=ROOT,
                            env=dict(os.environ, RUSTC_BOOTSTRAP="1"),
                            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    log.write_text(repr([str(x) for x in command]) + "\n" + result.stdout)
    fatal = any(message in result.stdout for message in
                ["internal compiler error", "rustc-LLVM ERROR", "LLVM ERROR:"])
    if (result.returncode == 0) != success or fatal or result.returncode < 0:
        raise AssertionError(f"unexpected compiler status {result.returncode}: {log}")
    return result.stdout


def command(source, target, output, level="2"):
    return [COMPILER, "-Zunstable-options", "--edition=2024", "--crate-type=lib",
            "--crate-name=asm_contract", "--target", ROOT / f"targets/mc6809-unknown-{target}.json",
            "--sysroot", ROOT / "build/sysroot", "-Cpanic=abort", "-Copt-level=" + level,
            "--emit=obj,asm,llvm-ir", "--out-dir", output, source]


def llvm_contracts(out):
    records = []
    for target in TARGETS:
        for level in ("0", "1", "2", "3"):
            name = f"goto-{target}-O{level}"
            invoke([ROOT / "build/llvm/bin/llc", "-global-isel=1", "-mcpu=mc6809",
                    "-mtriple=mc6809-unknown-" + target, "-O" + level,
                    "-verify-machineinstrs", "-filetype=obj",
                    ROOT / "tests/compiler/inline-asm-goto.ll", "-o", out / (name + ".o")],
                   out / (name + ".log"))
            # Audit the first pass that previously sank PHI values after asm-goto.
            if level != "0":
                mir = out / (name + ".mir")
                invoke([ROOT / "build/llvm/bin/llc", "-global-isel=1", "-mcpu=mc6809",
                        "-mtriple=mc6809-unknown-" + target, "-O" + level,
                        "-stop-after=localizer", ROOT / "tests/compiler/inline-asm-goto.ll",
                        "-o", mir], out / (name + "-localizer.log"))
                after_asm = False
                for line in mir.read_text().splitlines():
                    if re.match(r'  bb\.', line) or re.search(r'\b(?:G_BR|RET|RTS)', line):
                        after_asm = False
                    if 'INLINEASM_BR' in line:
                        after_asm = True
                    assert not (after_asm and 'G_CONSTANT' in line), 'PHI constant sunk past asm-goto'
            records.append(dict(target=target, opt=level, functions=8, status="PASS"))
    print("PASS LLVM asm-goto: 8 edge/output/loop/PHI cases, 3 targets, O0/O1/O2/O3", flush=True)
    return records


def positives(out):
    source = out / "positive.rs"
    source.write_text(HEADER + f'''
#[path={json.dumps(str(ROOT / "tests/inline_asm/registers.rs"))}]
mod witnesses;
#[unsafe(no_mangle)]
pub fn exercise(a: u16, b: u16, c: u16) -> u32 {{ witnesses::run(a, b, c) }}
#[unsafe(no_mangle)]
pub unsafe fn generic_byte(mut value: u8) -> u8 {{
    unsafe {{ asm!("inc{{value}}", value = inout(reg) value, options(nomem, nostack)); }}
    value
}}
#[unsafe(no_mangle)]
pub unsafe fn byte_output() -> u8 {{
    let value: u8;
    unsafe {{ asm!("ld{{value}} #90", value = out(reg_byte) value, options(nomem, nostack)); }}
    value
}}
#[unsafe(no_mangle)]
pub unsafe fn outputs() -> u16 {{
    let early: u16;
    unsafe {{ asm!("ld{{value}} #1234", value = out(reg_addr) early, options(nomem, nostack)); }}
    let late: u16;
    unsafe {{ asm!("ld{{value}} #4321", value = lateout(reg_data) late, options(nomem, nostack)); }}
    early ^ late
}}
#[cfg(not(target_os="os9"))]
#[unsafe(no_mangle)]
pub unsafe fn explicit_y(mut value: u16) -> u16 {{
    unsafe {{ asm!("leay 11,y", inout("Y") value, options(nomem, nostack)); }}
    value
}}
#[unsafe(no_mangle)]
pub unsafe fn preserves() {{ unsafe {{ asm!("nop", options(nomem, nostack, preserves_flags)); }} }}
#[unsafe(no_mangle)]
pub unsafe fn changes_flags() {{ unsafe {{ asm!("nop", options(nomem, nostack)); }} }}
#[unsafe(no_mangle)]
pub static ASM_CONSTANT: u16 = 48879;
#[unsafe(no_mangle)]
pub unsafe fn static_symbol() {{ unsafe {{ asm!("leax {{item}},pcr", item = sym ASM_CONSTANT, out("x") _, options(nomem, nostack)); }} }}
#[unsafe(no_mangle)]
pub unsafe fn clobbers() {{ unsafe {{ asm!("nop", out("a") _, out("b") _, out("x") _, out("cc") _); }} }}
#[unsafe(no_mangle)]
pub unsafe fn diverges() -> ! {{ unsafe {{ asm!("20:", "bra 20b", options(noreturn, nomem, nostack)); }} }}
''')
    records = []
    for target in TARGETS:
        for level in LEVELS:
            folder = out / f"{target}-O{level}"
            folder.mkdir()
            invoke(command(source, target, folder, level), folder / "compile.log")
            ir = (folder / "asm_contract.ll").read_text()
            for constraint in ["{a}", "{b}", "{d}", "{x}", "~{rs0}", "~{rs3}"]:
                assert constraint in ir, (target, level, constraint)
            assert "callbr" in ir, "label operand did not lower to asm-goto"
            assert "asm_global_increment" in ir and "naked_increment" in ir
            partial = next(line for line in ir.splitlines() if 'lda #90' in line)
            assert '{b}' in partial and '~{rs0}' in partial, 'partial D output lost ABI clobbers'
            preserved = re.search(r'define[^\n]*@preserves\([^\n]*\n(.*?)^}', ir, re.M | re.S)
            assert preserved and '~{cc}' not in preserved[1] and '~{memory}' not in preserved[1]
            changed = re.search(r'define[^\n]*@changes_flags\([^\n]*\n(.*?)^}', ir, re.M | re.S)
            assert changed and '~{cc}' in changed[1]
            if level != "0":
                assert "ldd #4444" not in ir, "discarded pure asm was retained"
            # The same sources must also reassemble through the external assembler.
            platform = "os9" if target == "os9" else "decb"
            invoke([ROOT / f"tools/mc6809-{platform}-clang", "-mcpu=mc6809", "-c",
                    folder / "asm_contract.s", "-o", folder / "reassembled.o"],
                   folder / "reassemble.log")
            records.append(dict(target=target, opt=level, status="PASS"))
            print("PASS inline asm", target, "O" + level, flush=True)
    return records


def negatives(out):
    cases = {
        "stack": ('asm!("", in("s") 0u16);', "stack pointer"),
        "frame": ('asm!("", in("u") 0u16);', "reserved"),
        "pc": ('asm!("", in("pc") 0u16);', "program counter"),
        "dp": ('asm!("", out("dp") _);', "direct-page"),
        "extension": ('asm!("", out("w") _);', "HD6309"),
        "unknown": ('asm!("", out("bogus") _);', "unknown register"),
        "byte_type": ('asm!("", in("a") 1u16);', "cannot be used"),
        "word_type": ('asm!("", in("d") 1u8);', "cannot be used"),
        "wide": ('asm!("/* {0} */", in(reg) 1u32);', "cannot be used"),
        "addr_byte": ('asm!("/* {0} */", in(reg_addr) 1u8);', "cannot be used"),
        "byte_word": ('asm!("/* {0} */", in(reg_byte) 1u16);', "cannot be used"),
        "cc_value": ('asm!("", in("cc") 1u8);', "clobber"),
        "rs_value": ('asm!("", in("rs0") 1u16);', "clobber"),
        "alias_ad": ('asm!("", in("a") 1u8, in("d") 2u16);', "conflicts"),
        "alias_bd": ('asm!("", out("b") _, out("d") _);', "conflicts"),
        "alias_case": ('asm!("", in("a") 1u8, in("A") 2u8);', "conflicts"),
        "early_alias": ('let v: u16; asm!("", in("a") 1u8, out("d") v);', "conflicts"),
        "modifier": ('asm!("tfr {0:z},{0:z}", in(reg) 1u16);', "invalid asm template modifier"),
        "abi": ('asm!("nop", clobber_abi("Rust"));', "invalid ABI"),
        "abi_generic_out": ('let v: u16; asm!("ld{0} #1", out(reg) v, clobber_abi("C"));', "generic outputs"),
        "generic_clobber": ('asm!("/* {0} */", out(reg_clobber) _);', "can only be used as a clobber"),
        "pure_output": ('asm!("nop", options(pure, nomem));', "pure"),
        "pure_memory": ('let v: u16; asm!("ld{0} #1", out(reg) v, options(pure));', "pure"),
        "dialect": ('asm!("nop", options(att_syntax));', "att_syntax"),
    }
    records = []
    for target in TARGETS:
        folder = out / (target + "-diagnostics")
        folder.mkdir()
        selected = dict(cases)
        if target == "os9":
            selected["os9_y"] = ('asm!("", out("y") _);', "OS-9 frame pointer")
        for name, (body, diagnostic) in selected.items():
            source = folder / (name + ".rs")
            source.write_text(HEADER + '#[unsafe(no_mangle)]\npub unsafe fn probe() { unsafe { ' + body + ' } }\n')
            text = invoke(command(source, target, folder), folder / (name + ".log"), success=False)
            assert diagnostic in text, (target, name, diagnostic, text)
            records.append(dict(target=target, case=name, status="PASS"))
        print("PASS", target, len(selected), "rejection diagnostics", flush=True)
    return records


def oracle(a, b, c):
    kind = c & 31
    if kind in (0, 8): return (a + 37) & 65535
    if kind == 1: return (a + 1) & 255
    if kind in (2, 12): return (a + 3) & 65535
    if kind == 3: return (a + 9) & 65535
    if kind == 4: return (((a >> 8) ^ 90) << 8) | ((b & 255) ^ 165)
    if kind == 5: return a ^ 0x5aa5
    if kind == 6: return b if b & 1 else a
    if kind == 7:
        live = (((a << 16) | b) * 17) & 0xffffffff
        live = ((live << 5) | (live >> 27)) & 0xffffffff
        return (live + (((a ^ b) * 3 + 7) & 65535)) & 0xffffffff
    if kind == 9: return 90 + (a & 1)
    if kind == 10: return (a + 13) & 65535
    if kind == 11: return (a + 17) & 65535
    if kind == 13: return a
    if kind == 14: return (a + 11) & 65535
    if kind == 16: return (((a + b) & 65535) << 16) | int(a + b > 65535)
    if kind == 17: return int(a < b)
    if kind == 18: return int(a + b > 65535)
    if kind == 19:
        value = (a + 37) & 65535
        return value | (65536 if value & 256 else 0)
    if kind == 20:
        value = (a + 3) & 65535
        return value | (65536 if value >= 32768 else 0)
    return (a << 16) | (b << 8) | 90


def execute(out, jobs):
    if not os.environ.get("XROAR"):
        raise RuntimeError("--execute requires XROAR")
    vectors = [dict(input=[a, b, kind], expected=oracle(a, b, kind))
               for kind in range(21)
               for a, b in [(0, 0), (65535, 65535), (32767, 32768),
                            (32768, 32767), (0xaaaa, 0x5555), (0x80ff, 0xff01)]]
    manifest = out / "execution.json"
    manifest.write_text(json.dumps([dict(id="inline_asm_contract", source="tests/inline_asm/registers.rs",
                                       requires=[], rust_features=["asm_experimental_arch", "asm_goto_with_outputs"],
                                       targets=["host", "rom", "decb", "os9"], vectors=vectors)], indent=2) + "\n")
    records = []
    jobspecs = [(level, target, extra, result_id)
               for level in ("0", "2")
               for target, extra, result_id in [
                   ("rom", [], "rom"),
                   ("decb", ["--storage", "hdbdos"], "decb"),
                   ("os9", ["--os9-profile", "nitros9-l1"], "os9-l1"),
                   ("os9", ["--os9-profile", "nitros9-l2"], "os9-l2")]]

    def run_job(job):
        level, target, extra, result_id = job
        folder = out / f"execute-{result_id}-O{level}"
        invoke([sys.executable, ROOT / "tools/smoke.py", "--manifest", manifest,
                "--case", "inline_asm_contract", "--target", target, "--opt", level,
                "--overflow-checks", "on", "--results-dir", folder, *extra],
               out / f"execute-{result_id}-O{level}.log")
        results = [json.loads(p.read_text()) for p in folder.glob("*/inline_asm_contract/O*/result.json")]
        assert len(results) == 1 and results[0]["status"] == "PASS", folder
        assert len(results[0]["vectors"]) == len(vectors)
        assert all(v["verified"] for v in results[0]["vectors"])
        return dict(target=result_id, opt=level, vectors=len(vectors), status="PASS")

    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        for result in pool.map(run_job, jobspecs):
            records.append(result)
            print("PASS executed inline asm", result['target'], "O" + result['opt'], len(vectors), "vectors", flush=True)
            (out / 'execution-progress.json').write_text(json.dumps(records, indent=2) + '\n')
    return records

def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "build/inline-asm-contract")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--jobs", type=int, default=2, help="independent execution groups; each OS-9 group uses four vector workers")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    libraries = sorted((COMPILER.parent.parent / 'lib').glob('librustc_driver*.so'))
    report = dict(compiler_sha256=hashlib.sha256(COMPILER.read_bytes()).hexdigest(),
                  compiler_drivers={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in libraries},
                  llvm_sha256=hashlib.sha256((ROOT / 'build/llvm/lib/libLLVM.so.24.0git').read_bytes()).hexdigest(),
                  source_sha256={name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in
                                 ['runtime/mc6809_inline_asm.rs', 'tools/inline_asm_llvm.py',
                                  'tools/test_inline_asm.py', 'tests/inline_asm/registers.rs',
                                  'tests/compiler/inline-asm-goto.ll', 'patches/rustc-mc6809.patch',
                                  'patches/llvm-mc6809-rust.patch']})
    try:
        report['llvm_goto'] = llvm_contracts(out)
        report['positives'] = positives(out)
        report['negatives'] = negatives(out)
        if args.execute:
            report['execution'] = execute(out, args.jobs)
        report['status'] = 'PASS'
    except Exception as error:
        report.update(status='FAIL', error=str(error))
        raise
    finally:
        (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")



if __name__ == "__main__":
    main()
