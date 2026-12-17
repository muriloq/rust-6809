#!/usr/bin/env python3
"""Run the Rust port of DrPitre's kr16 suite with its published USIM harness."""

import argparse
from collections import Counter
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PORT = ROOT / "benchmarks/kr16"
SUITE_REVISION = "543c704dfa064e6e43d9062a7da8004849dbb236"
SDK = ROOT / ".sources/mc6809"
RUST = ROOT / "build/rust/host/stage1/bin/rustc"
LLVM = ROOT / "build/llvm"
SYSROOT = ROOT / "build/sysroot"
TARGET = ROOT / "targets/mc6809-unknown-none.json"


def hash_file(path):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return {"path": str(path.resolve()), "sha256": digest.hexdigest()}


def write_json(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n")
    temporary.replace(path)


def import_suite(suite):
    def git(*args):
        return subprocess.run(["git", "-C", suite, *args], check=True,
                              capture_output=True, text=True).stdout.strip()
    if git("rev-parse", "HEAD") != SUITE_REVISION:
        raise ValueError(f"expected the benchmark checkout at {SUITE_REVISION}")
    modified = git("diff", "--name-only", "HEAD", "--", "adapters/kr16-llvm.ld",
                   "adapters/kr16-usim.asm", "adapters/usim-bench.cpp", "benchmarks/kr16",
                   "tools/check.py", "tools/shared_suite.py", "tools/run-cmoc.py",
                   "tools/execution_metrics.py", "tools/usim_metadata.py", "tools/usim-revision.txt")
    if modified:
        raise ValueError(f"benchmark checkout inputs were modified: {modified}")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(suite / "tools"))
    from check import SEEDS
    from execution_metrics import boundary_address, code_size_without_harness, instruction_counts
    from shared_suite import REFERENCES, sources
    from usim_metadata import emulator_metadata

    spec = importlib.util.spec_from_file_location("kr16_srec_reader", suite / "tools/run-cmoc.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return (SEEDS, REFERENCES, sources, emulator_metadata, boundary_address,
            instruction_counts, code_size_without_harness, module.loaded_bytes)


def translate_llvm_harness(source):
    # Same directive and label translation as the pinned run-kr16.py LLVM branch.
    directives = {"export": ".globl", "import": ".extern", "ifdef": ".ifdef",
                  "else": ".else", "endc": ".endif"}
    lines = [".set LLVM_ABI, 1"]
    for line in source.splitlines():
        words = line.split()
        if words and not line.lstrip().startswith(";"):
            op = words[0]
            if op == "section":
                line = '        .section .start,"ax"'
            elif op == "endsection":
                continue
            elif op in directives:
                line = "        " + " ".join([directives[op], *words[1:]])
            elif not line.startswith(" "):
                line += ":"
            line = line.replace("$", "0x")
        lines.append(line)
    return "\n".join(lines) + "\n"


def run(command, folder, log, env):
    argv = [str(arg) for arg in command]
    with log.open("a") as evidence:
        evidence.write(json.dumps(argv) + "\n")
        evidence.flush()
        result = subprocess.run(argv, cwd=folder, env=env, capture_output=True, text=True, timeout=60)
        evidence.write(result.stdout + result.stderr)
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise ValueError(f"{argv[0]} exited with {result.returncode}: {detail}")
    return result


def compile_rust(source, folder, level, env, log):
    run([RUST, "-Zunstable-options", "--edition=2024", "--crate-type=rlib",
         "--crate-name", source.stem, "--target", TARGET, "--sysroot", SYSROOT,
         "-Cpanic=abort", "-Ccodegen-units=1", "-Coverflow-checks=off", "-Clto=off",
         f"-Copt-level={level}", "--emit=asm,llvm-ir,obj", "--out-dir", folder, source],
        folder, log, env)
    return folder / (source.stem + ".o")


def benchmark(folder, reference, sources, level, harness, usim, suite, env, api, panic):
    seeds, boundary_address, instruction_counts, code_size_without_harness, loaded_bytes = api
    name = reference.__name__
    folder.mkdir()
    log = folder / "commands.log"
    phase = "compilation"
    row = {"benchmark": name, "status": "FAIL"}
    try:
        files = [PORT / Path(source).with_suffix(".rs") for source in sources(name)]
        row["sources"] = [hash_file(file) for file in files]
        objects = [compile_rust(file, folder, level, env, log) for file in files]
        phase = "linking"
        # Keep the same bare-metal SDK and common harness as the local C run.
        # Discard unused core sections that would otherwise pull in platform services.
        core = SYSROOT / "lib/rustlib/mc6809-unknown-none/lib"
        builtins = SDK / "lib/clang/24/lib/mc6809-unknown-unknown/libclang_rt.builtins.a"
        libc = SDK / "lib/clang-runtimes/mc6809-unknown-unknown/lib/libc.a"
        executable, mapfile = folder / (name + ".elf"), folder / (name + ".map")
        # The upstream size reader recognizes the harness by this object name.
        local_harness = folder / "harness.o"
        os.link(harness, local_harness)
        run([SDK / "bin/mc6809-ld", "--gc-sections", "-T", suite / "adapters/kr16-llvm.ld",
             "-Map=" + str(mapfile), "-o", executable, local_harness, *objects,
             "--start-group", panic, core / "libcore.rlib", core / "libcompiler_builtins.rlib",
             builtins, libc, "--end-group"], folder, log, env)
        srec = folder / (name + ".srec")
        run([SDK / "bin/mc6809-objcopy", "-O", "srec", executable, srec], folder, log, env)

        phase = "execution"
        linkmap = mapfile.read_text()
        boundaries = {
            "USIM_BENCH_BEGIN": f"{boundary_address(linkmap, 'bench_begin'):x}",
            "USIM_BENCH_END": f"{boundary_address(linkmap, 'bench_end'):x}",
        }
        with log.open("a") as evidence:
            evidence.write(json.dumps(boundaries) + "\n")
        execution = run([usim, srec], folder, log, dict(env, **boundaries))
        counts = instruction_counts(execution.stderr, seeds)
        actual = [tuple(int(word, 16) for word in line.split()) for line in execution.stdout.splitlines()]
        expected = [(seed, reference(seed)) for seed in seeds]
        size = loaded_bytes(srec)
        code, harness_size = code_size_without_harness(linkmap, size)
        # Record compiler object text separately from size with linked helpers.
        sections = run([SDK / "bin/mc6809-size", "-A", *objects], folder, log, env).stdout
        text_sizes = re.findall(r"^\.text(?:\.\S+)?\s+(\d+)\s+\d+\s*$", sections, re.M)
        if not text_sizes:
            raise ValueError("no kernel text section found")
        row.update(actual=actual, expected=expected, instructions_by_seed=counts,
                   instructions=sum(count["instructions"] for count in counts),
                   code_bytes=code, loaded_bytes=size, harness_bytes=harness_size,
                   kernel_code_bytes=sum(map(int, text_sizes)))
        if actual == expected:
            row["status"] = "PASS"
        else:
            row.update(failure_stage="verification", error="checksum mismatch")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        row.update(failure_stage=phase, error=str(error))
    write_json(folder / "result.json", row)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", type=Path, required=True, help="pinned 6809-c-benchmarks checkout")
    parser.add_argument("--usim", type=Path, help="override the suite's pinned benchmark USIM")
    parser.add_argument("--output", type=Path, required=True, help="new output directory")
    parser.add_argument("--optimization", action="append", choices=("0", "2", "s", "z"))
    parser.add_argument("--case", action="append", help="select a kernel by its upstream name")
    args = parser.parse_args()
    suite = args.suite.resolve()
    usim = args.usim.resolve() if args.usim else suite / "build/toolchain/bin/usim"
    seeds, references, sources, emulator_metadata, *metrics = import_suite(suite)
    known = {ref.__name__ for ref in references}
    if args.case and set(args.case) - known:
        parser.error(f"unknown cases: {', '.join(sorted(set(args.case) - known))}")
    output = args.output.resolve()
    output.mkdir(parents=True)
    env = {key: val for key, val in os.environ.items() if key not in ("LD_PRELOAD", "LD_LIBRARY_PATH")}
    env["RUSTC_BOOTSTRAP"] = "1"
    log = output / "commands.log"
    banner = run([usim, "--version"], output, log, env).stdout
    clang = ROOT / "tools/mc6809-clang"
    provenance = {"upstream_revision": SUITE_REVISION, "toolchain": {
        role: hash_file(path) for role, path in (
            ("rustc", RUST), ("llvm_library", LLVM / "lib/libLLVM.so.24.0git"),
            ("clang", LLVM / "bin/clang"), ("linker", SDK / "bin/mc6809-ld"), ("usim", usim),
            ("target", TARGET), ("panic_source", PORT / "support/panic.rs"),
        )}, **emulator_metadata(banner)}
    write_json(output / "provenance.json", provenance)

    assembly = output / "harness.s"
    assembly.write_text(translate_llvm_harness((suite / "adapters/kr16-usim.asm").read_text()))
    harness = output / "harness.o"
    run([clang, "-mcpu=mc6809", "-fno-pie", "-c", assembly, "-o", harness], output, log, env)
    panic_object = compile_rust(PORT / "support/panic.rs", output, "s", env, log)
    panic = output / "libkr16_panic.a"
    run([SDK / "bin/llvm-ar", "rcs", panic, panic_object], output, log, env)

    report = {"provenance": provenance, "modes": []}
    for level in dict.fromkeys(args.optimization or ["0", "2", "s", "z"]):
        folder = output / f"O{level}"
        folder.mkdir()
        rows = []
        for ref in references:
            if args.case and ref.__name__ not in args.case:
                continue
            row = benchmark(folder / ref.__name__, ref, sources, level, harness, usim,
                            suite, env, (seeds, *metrics), panic)
            rows.append(row)
            status = row["status"]
            if status == "FAIL":
                status += f" ({row['failure_stage']}, see {ref.__name__}/result.json)"
            print(f"-O{level} {ref.__name__}: {status}", flush=True)
        mode = {"optimization": f"-O{level}", "rows": rows,
                "statuses": dict(Counter(row["status"] for row in rows))}
        if all(row["status"] == "PASS" for row in rows):
            mode.update(checks_passed=len(rows) * len(seeds),
                        code_bytes=sum(row["code_bytes"] for row in rows),
                        instructions=sum(row["instructions"] for row in rows))
        write_json(folder / "report.json", mode)
        report["modes"].append(mode)
    report["status"] = "PASS" if all("FAIL" not in m["statuses"] for m in report["modes"]) else "FAIL"
    write_json(output / "summary.json", report)
    return int(report["status"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
