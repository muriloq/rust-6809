#!/usr/bin/env python3
"""Shared Rust host/6809 execution regressions. A missing prerequisite is a failure."""
import argparse
import concurrent.futures
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import traceback

from coco import CoCo, DONE, MAILBOX, PANIC, READY, RunnerError, TrapError
from ebdt_disk import disk_image, read_files
from os9 import PROFILES

ROOT = Path(__file__).resolve().parents[1]
STATUSES = ("PASS", "WRONG_RESULT", "COMPILE_FAIL", "ASSEMBLE_OR_LINK_FAIL",
            "PANIC_OR_TRAP", "TIMEOUT", "UNSUPPORTED", "RUNNER_ERROR")


class StageFailure(Exception):
    def __init__(self, status, detail):
        self.status, self.detail = status, detail


def command(args, log, failure, timeout=120, env=None):
    with Path(log).open("a") as out:
        out.write("$ " + repr([str(a) for a in args]) + "\n")
        out.flush()
        try:
            run = subprocess.run([str(a) for a in args], stdout=out, stderr=subprocess.STDOUT,
                                 timeout=timeout, cwd=ROOT, env=env)
        except subprocess.TimeoutExpired:
            raise StageFailure("TIMEOUT", f"command exceeded {timeout}s: {args[0]}")
        except OSError as error:
            raise StageFailure("RUNNER_ERROR", str(error))
        if run.returncode:
            raise StageFailure(failure, f"exit {run.returncode}; see {log}")


def require_capabilities(case, target):
    enabled = json.loads((ROOT / "tests/capabilities.json").read_text()).get(target, [])
    missing = set(case["requires"]) - set(enabled)
    if missing:
        raise StageFailure("UNSUPPORTED", f"{target} capabilities not enabled: {sorted(missing)}")


def symbols(path):
    result = {}
    # lld's map has VMA, LMA, size, alignment, followed by the symbol.
    for line in Path(path).read_text().splitlines():
        columns = line.split()
        if len(columns) == 5 and re.fullmatch(r"[0-9a-fA-F]+", columns[0]):
            result[columns[4]] = int(columns[0], 16)
    return result


def pack_disk(binary, output):
    validate_decb(Path(binary).read_bytes())
    files = [("TEST.BIN", 2, 0, Path(binary).read_bytes()),
             ("TEST.BAS", 0, 255,
              b'10 CLEAR 200,&H3DEF\r20 LOADM "TEST.BIN"\r30 EXEC\r40 POKE &H3E10,66\r')]
    image = disk_image(files)
    decoded = read_files(image)
    for name, kind, flag, data in files:
        if (decoded[name]["type"], decoded[name]["ascii"], decoded[name]["data"]) != (kind, flag, data):
            raise RunnerError("disk read-back mismatch")
    Path(output).write_bytes(image)


def validate_decb(data):
    """Check the existing DECB envelope and the CoCo 1/2 RAM bounds."""
    position, loaded = 0, []
    while position + 5 <= len(data):
        kind = data[position]
        length = int.from_bytes(data[position + 1:position + 3], "big")
        address = int.from_bytes(data[position + 3:position + 5], "big")
        position += 5
        if kind == 0xff:
            if length or position != len(data) or not any(lo <= address < hi for lo, hi in loaded):
                raise RunnerError("invalid DECB entry/end record")
            return
        if kind != 0 or not length or position + length > len(data):
            raise RunnerError("invalid DECB load record")
        if address < 0x3f00 or address + length > 0x8000:
            raise RunnerError("DECB image exceeds reserved CoCo 1/2 RAM")
        loaded.append((address, address + length))
        position += length
    raise RunnerError("missing DECB execution record")


def validate_result(memory, sequence, expected):
    if len(memory) < 16 or int.from_bytes(memory[:2], "big") != DONE or int.from_bytes(memory[10:12], "big") != sequence:
        raise RunnerError("completion marker/vector ID mismatch")
    actual = int.from_bytes(memory[12:16], "big")
    return actual, "PASS" if actual == expected else "WRONG_RESULT"


def validate_guards(before, after):
    if before != b"\xa5" * 16 or after != b"\x5a" * 16:
        raise RunnerError("result-block canary overwritten")


def verified_outcome(record, vector):
    expected = vector.get("expected_status", "PASS")
    return record["status"] == expected and (expected != "PANIC_OR_TRAP" or record.get("panic_handler_reached", False))


def build_rom(folder, level, clang, libraries, probes, transport=None, patched_c=False):
    sources = [ROOT / "runtime/cartridge.S", transport or ROOT / "tests/adapters/transport.c", ROOT / "runtime/mulhi.c", *probes]
    objects = []
    for index, source in enumerate(sources):
        if Path(source).suffix == ".o":
            objects.append(source)
            continue
        output = folder / f"adapter-{index}.o"
        if patched_c and Path(source).suffix=='.c':
            from native_cc import compile_c
            compile_c(clang,source,output,level,folder/'link.log')
            objects.append(output)
            continue
        command([clang, "-mcpu=mc6809", "-O" + str(level), "-fno-pic", "-fno-pie",
                 "-ffunction-sections", "-fdata-sections", "-Xclang", "-target-feature", "-Xclang", "-static-stack",
                 "-DROM_TEST_POISON=1", "-c", source, "-o", output], folder / "link.log", "ASSEMBLE_OR_LINK_FAIL")
        objects.append(output)
    command([ROOT / ".sources/mc6809/bin/ld.lld", "-T", ROOT / "runtime/cartridge.ld", "--gc-sections",
             "-Map=" + str(folder / "program.map"), *objects, folder / "regression.o", "--start-group",
             libraries / "libcore.rlib", libraries / "libcompiler_builtins.rlib",
             ROOT / ".sources/mc6809/lib/clang-runtimes/mc6809-unknown-unknown/lib/libc.a", "--end-group",
             "-o", folder / "cartridge.elf"], folder / "link.log", "ASSEMBLE_OR_LINK_FAIL")
    command([ROOT / ".sources/mc6809/bin/mc6809-objcopy", "-O", "binary", folder / "cartridge.elf",
             folder / "cartridge.bin"], folder / "link.log", "ASSEMBLE_OR_LINK_FAIL")
    raw = (folder / "cartridge.bin").read_bytes()
    if len(raw) > 0x4000:
        raise RunnerError("cartridge exceeds 16 KiB")
    (folder / "test.rom").write_bytes(raw.ljust(0x4000, b"\xff"))


def execute(folder, vectors, kind="decb", artifact=None, attach_delay=0, ready_revisits=0, reuse_rom=False):
    labels = symbols(folder / "program.map")
    ready, complete = labels["inputs_ready"], labels["results_ready"]
    results = []
    if reuse_rom and kind != "rom":
        raise RunnerError("CRT restart is only supported for cartridge ROM")
    persistent = None
    with contextlib.ExitStack() as stack:
        for sequence, vector in enumerate(vectors, 1):
            prefix = folder / f"vector-{sequence:03}"
            record = dict(input=vector["input"], expected=vector["expected"])
            machine = None
            try:
                if reuse_rom:
                    if persistent is None:
                        persistent = stack.enter_context(CoCo(artifact, folder / "batch.xroar.log", kind, attach_delay))
                    context = contextlib.nullcontext(persistent)
                else:
                    context = CoCo(artifact or folder / "test.dsk", prefix.with_suffix(".xroar.log"), kind, attach_delay)
                with context as machine:
                    remote = machine.remote
                    if reuse_rom and sequence > 1:
                        # Execute the real cartridge CRT again: reset S/DP, scratch,
                        # BSS, initialized data, and guards. Never inject test code.
                        remote.set_register("pc", labels["_start"])
                        remote.until(ready)
                    record["runtime_reset"] = "cartridge_crt" if reuse_rom else "fresh_machine"
                    record["attached_after_ready"] = int.from_bytes(remote.read(MAILBOX, 2), "big") == READY
                    if not record["attached_after_ready"]:
                        remote.until(ready)
                    for _ in range(ready_revisits):
                        # Advance beyond the current entry before waiting for its
                        # next visit; a breakpoint at the current PC proves nothing.
                        if remote.registers()["pc"] == ready:
                            remote.command("s")
                        remote.until(ready)
                    record["ready_revisits"] = ready_revisits
                    entry_sp = int.from_bytes(remote.read(labels["__decb_entry_sp"], 2), "big") if kind == "decb" else None
                    entry_dp = remote.read(labels["__decb_entry_dp"], 1)[0] if kind == "decb" else None
                    return_pc = int.from_bytes(remote.read(entry_sp, 2), "big") if kind == "decb" else None
                    if int.from_bytes(remote.read(MAILBOX, 2), "big") != READY:
                        raise RunnerError("program reached input breakpoint without READY marker")
                    payload = sequence.to_bytes(2, "big") + b"".join(n.to_bytes(2, "big") for n in vector["input"])
                    remote.write(MAILBOX + 2, payload)
                    # Also stop at the Rust panic handler, if linked.
                    panic = labels.get("rust_panic")
                    if panic is not None:
                        remote.breakpoint(panic)
                    trap = labels.get("native_trap")
                    if trap is not None:
                        remote.breakpoint(trap)
                    try:
                        remote.until(complete)
                    except (RunnerError, TimeoutError):
                        if trap is not None and remote.registers().get("pc") == trap:
                            raise StageFailure("PANIC_OR_TRAP", "freestanding abort/_exit trap reached")
                        if int.from_bytes(remote.read(MAILBOX, 2), "big") == PANIC:
                            record["panic_handler_reached"] = True
                            raise StageFailure("PANIC_OR_TRAP", "Rust panic handler reached")
                        raise
                    memory = remote.read(MAILBOX, 32)
                    prefix.with_suffix(".memory.bin").write_bytes(memory)
                    validate_guards(remote.read(0x3df0, 16), memory[16:32])
                    record["result_canaries"] = True
                    record["registers"] = remote.registers()
                    record["actual"], record["status"] = validate_result(memory, sequence, record["expected"])
                    if kind == "decb":
                        remote.until(return_pc)
                        restored = remote.registers()
                        record["returned_to_basic"] = restored["s"] == entry_sp + 2 and restored["dp"] == entry_dp
                        if not record["returned_to_basic"]:
                            raise RunnerError("BASIC stack/direct-page restoration failed")
                    else:
                        remote.until(labels["rom_complete"])
                        restored = remote.registers()
                        record["returned_from_main"] = restored["s"] == 0x3d00 and restored["dp"] == 0x20
                        if not record["returned_from_main"]:
                            raise RunnerError("cartridge stack/direct-page restoration failed")
                        if remote.read(0x3500, 16) != b"\xa5" * 16:
                            raise RunnerError("cartridge stack guard overwritten")
                        expected_rom = Path(artifact).read_bytes()[:0x3f00]
                        actual_rom = remote.read(0xc000, 0x3f00)
                        record["rom_sha256"] = hashlib.sha256(actual_rom).hexdigest()
                        if actual_rom != expected_rom:
                            raise RunnerError("cartridge ROM mapping/content mismatch")
            except StageFailure as error:
                record.update(status=error.status, detail=error.detail)
            except TrapError as error:
                record.update(status="PANIC_OR_TRAP", detail=str(error))
            except TimeoutError as error:
                record.update(status="TIMEOUT", detail=str(error))
            except Exception as error:
                record.update(status="RUNNER_ERROR", detail=str(error))
            if reuse_rom and record.get("status") not in ("PASS", "WRONG_RESULT") and machine is not None:
                try:
                    regs = machine.remote.registers()
                    prefix.with_suffix(".crash.json").write_text(json.dumps(dict(registers=regs, mailbox=machine.remote.read(MAILBOX,32).hex()),indent=2)+"\n")
                except Exception:
                    pass
            record["verified"] = verified_outcome(record, vector)
            results.append(record)
            prefix.with_suffix(".json").write_text(json.dumps(record, indent=2) + "\n")
    return results


def run_case(case, level, args):
    report_id = PROFILES[args.os9_profile]["result_id"] if args.target == "os9" else args.target
    folder = args.results_dir / report_id / case["id"] / f"O{level}"
    previous = folder / "result.json"
    if folder.exists():
        try:
            status = json.loads(previous.read_text()).get("status")
        except (OSError, ValueError):
            status = "INTERRUPTED"
        category = "history" if status == "PASS" else "failures"
        archive = ROOT / "build" / category / report_id / case["id"] / (f"O{level}-" + str(time.time_ns()))
        archive.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(folder), archive)
    folder.mkdir(parents=True, exist_ok=True)
    result = dict(id=case["id"], optimization=level, target=report_id, overflow_checks=args.overflow_checks)
    if args.target == "os9":
        result["os9_profile"] = args.os9_profile
    try:
        if not args.host_only:
            require_capabilities(case, args.target)
        information = ROOT / "build/build-info.json"
        if information.exists():
            shutil.copyfile(information, folder / "build-info.json")
        shutil.copyfile(ROOT / case.get("source", "tests/cases/" + case["id"] + ".rs"), folder / "case.rs")
        result["source_sha256"] = hashlib.sha256((folder / "case.rs").read_bytes()).hexdigest()
        result["compiler_llvm_sha256"] = args.llvm_sha256
        (folder / "vectors.json").write_text(json.dumps(case, indent=2) + "\n")
        shutil.copyfile(ROOT / "tests/adapters/host.rs", folder / "host.rs")
        if "assembly_probe" in case["requires"]:
            with (folder / "host.rs").open("a") as out:
                out.write('\ninclude!(' + json.dumps(str(ROOT / "tests/adapters/host_abi.rs")) + ');\n')
        host_links = []
        if "c_aggregate" in case["requires"]:
            command(["cc", "-c", ROOT / "tests/adapters/aggregate.c", "-o", folder / "host-aggregate.o"],
                    folder / "host-compile.log", "COMPILE_FAIL")
            host_links = ["-Clink-arg=" + str(folder / "host-aggregate.o")]
        if "aligned_pointer" in case["requires"]:
            command(["cc", "-c", ROOT / "tests/adapters/aligned.c", "-o", folder / "host-aligned.o"],
                    folder / "host-compile.log", "COMPILE_FAIL")
            host_links += ["-Clink-arg=" + str(folder / "host-aligned.o")]
        if "stress_runtime" in case["requires"]:
            command(["cc", "-O0", "-ffunction-sections", "-fdata-sections", "-c", ROOT / "tests/adapters/stress.c", "-o", folder / "host-stress.o"],
                    folder / "host-compile.log", "COMPILE_FAIL")
            host_links += ["-Clink-arg=" + str(folder / "host-stress.o")]
        if "combinations_runtime" in case["requires"]:
            command(["cc", "-O0", "-ffunction-sections", "-fdata-sections", "-c", ROOT / "tests/adapters/combinations.c", "-o", folder / "host-combinations.o"], folder / "host-compile.log", "COMPILE_FAIL")
            host_links += ["-Clink-arg=" + str(folder / "host-combinations.o")]
        if "native_mulhi" in case["requires"]:
            command(["cc", "-O0", "-c", ROOT / "runtime/mulhi.c", "-o", folder / "host-mulhi.o"],
                    folder / "host-compile.log", "COMPILE_FAIL")
            host_links += ["-Clink-arg=" + str(folder / "host-mulhi.o")]
        command([args.host_rustc, "--edition=2024", "-C", f"opt-level={level}", "-C", "overflow-checks=" + args.overflow_checks, *host_links, folder / "host.rs", "-o", folder / "host"],
                folder / "host-compile.log", "COMPILE_FAIL")
        for vector in case["vectors"]:
            host = subprocess.run([str(folder / "host"), *map(str, vector["input"])], timeout=10, text=True, capture_output=True)
            with (folder / "host-execution.log").open("a") as out:
                out.write(repr(vector) + "\n" + host.stdout + host.stderr)
            if vector.get("expected_status") == "PANIC_OR_TRAP":
                if host.returncode == 0:
                    raise StageFailure("WRONG_RESULT", "host did not panic")
            elif host.returncode or int(host.stdout) != vector["expected"]:
                result["host_failed_input"] = vector["input"]
                result["host_actual_output"] = host.stdout
                raise StageFailure("WRONG_RESULT", f"host: {host.stdout.strip()} != {vector['expected']}")
        result["host"] = "PASS"
        if args.host_only:
            result["status"] = "PASS"
            return result
        target = ROOT / "targets" / {"decb": "mc6809-unknown-decb.json", "rom": "mc6809-unknown-none.json", "os9": "mc6809-unknown-os9.json"}[args.target]
        shutil.copyfile(ROOT / "tests/adapters" / ("os9_core.rs" if args.target == "os9" else "target.rs"), folder / "target.rs")
        env = dict(os.environ, RUSTC_BOOTSTRAP="1")
        command([args.rustc, "-Zunstable-options", "--edition=2024", "--target", target, "--sysroot", ROOT / "build/sysroot",
                 "-C", "panic=abort", "-C", f"opt-level={level}", "-C", "overflow-checks=" + args.overflow_checks, "-C", "codegen-units=1",
                 "--emit=obj,asm,llvm-ir", "--crate-name", "regression", folder / "target.rs",
                 "--out-dir", folder], folder / "rust-compile.log", "COMPILE_FAIL", env=env)
        if set(case.get("groups", [])) & {"stress", "combinations"}:
            from stress_checks import check_case
            result["coverage"] = check_case(folder, case["id"], level)
        probes = [ROOT / "tests/adapters/abi.S"] if "assembly_probe" in case["requires"] else []
        if "c_aggregate" in case["requires"]:
            probes += [ROOT / "tests/adapters/aggregate.c"]
        if "aligned_pointer" in case["requires"]:
            probes += [ROOT / "tests/adapters/aligned.c"]
        if "stress_runtime" in case["requires"]:
            probes += [ROOT / "tests/adapters/stress.c", ROOT / "tests/adapters/stress.S"]
        if "combinations_runtime" in case["requires"]:
            c_source=ROOT / "tests/adapters/combinations.c"
            if case.get('native_codegen')=='patched-llvm':
                from native_cc import compile_c
                c_source=folder/'combinations-native.o'
                compile_c(args.clang,ROOT/'tests/adapters/combinations.c',c_source,level,folder/'link.log',os9=args.target=='os9')
                result['native_codegen']='Clang IR + project LLVM'
            probes += [c_source, ROOT / "tests/adapters/combinations.S"]
        libraries = ROOT / "build/sysroot/lib/rustlib" / target.stem / "lib"
        if args.target == "decb":
            command([args.clang, "-mcpu=mc6809", "-ffunction-sections", "-fdata-sections", "-O" + str(level), ROOT / "tests/adapters/transport.c", ROOT / "runtime/mulhi.c", *probes,
                     folder / "regression.o", libraries / "libcore.rlib", libraries / "libcompiler_builtins.rlib",
                     "-Wl,--gc-sections", "-Wl,-Map=" + str(folder / "program.map"),
                     "-o", folder / "test.bin"], folder / "link.log", "ASSEMBLE_OR_LINK_FAIL")
            pack_disk(folder / "test.bin", folder / "test.dsk")
            artifact = folder / "test.dsk"
        elif args.target == "rom":
            build_rom(folder, level, args.clang, libraries, probes)
            artifact = folder / "test.rom"
        else:
            flags = ["-Wl,--gc-sections", "-Wl,--defsym=__heap_size=128", "-Wl,--defsym=__os9_mem_request=4096"]
            native_flags = ["-DOS9_COCO3=1"] if PROFILES[args.os9_profile]["machine"] == "coco3" else []
            if PROFILES[args.os9_profile]["completion"] == "native":
                command([args.clang, "-mcpu=mc6809", "-O2", "-DOS9_EMULATOR_COMPLETE=1", ROOT / "runtime/os9_completion.c", *flags,
                         "-o", folder / "finish.os9"], folder / "link.log", "ASSEMBLE_OR_LINK_FAIL")
            command([args.clang, "-mcpu=mc6809", "-ffunction-sections", "-fdata-sections", "-O" + str(level), *native_flags, ROOT / "tests/adapters/os9.c", ROOT / "tests/adapters/os9_locations.S", ROOT / "runtime/mulhi.c", *probes,
                     folder / "regression.o", libraries / "libcore.rlib", libraries / "libcompiler_builtins.rlib", *flags,
                     "-Wl,--os9-name=regression", "-Wl,-Map=" + str(folder / "program.map"), "-o", folder / "test.os9"],
                    folder / "link.log", "ASSEMBLE_OR_LINK_FAIL")
            mmu_padding = [ROOT / "runtime/os9_mmu_padding.S"] if native_flags else []
            command([args.clang, "-mcpu=mc6809", "-O2", *native_flags, ROOT / "runtime/os9_supervisor.c", ROOT / "runtime/os9_supervisor.S", *mmu_padding,
                     *flags, "-o", folder / "runner.os9"], folder / "link.log", "ASSEMBLE_OR_LINK_FAIL")
            if case.get("os9_relocation"):
                command([args.clang, "-mcpu=mc6809", "-O2", *native_flags, ROOT / "runtime/os9_supervisor.c", ROOT / "runtime/os9_supervisor.S", *mmu_padding,
                         "-DOS9_PAD=1", "-Wl,--gc-sections", "-Wl,--os9-name=runner", "-Wl,--defsym=__heap_size=896",
                         "-Wl,--defsym=__os9_mem_request=6144", "-o", folder / "runner-padded.os9"],
                        folder / "link.log", "ASSEMBLE_OR_LINK_FAIL")
                command([args.clang, "-mcpu=mc6809", "-O2", *native_flags, ROOT / "runtime/os9_padding.c", *mmu_padding, *flags,
                         "-o", folder / "padding.os9"], folder / "link.log", "ASSEMBLE_OR_LINK_FAIL")
            command([sys.executable, ROOT / ".sources/llvm/tools/os9-module-check", folder / "test.os9", folder / "runner.os9"],
                    folder / "module-check.log", "ASSEMBLE_OR_LINK_FAIL")
        if args.target == "os9":
            from os9 import execute_os9
            result["vectors"] = execute_os9(folder, case.get("target_vectors", case["vectors"]), relocate=case.get("os9_relocation", False), profile=args.os9_profile, executor=args.vector_executor)
        else:
            result["vectors"] = execute(folder, case.get("target_vectors", case["vectors"]), args.target, artifact,
                                        attach_delay=case.get("attach_delay", 0), ready_revisits=case.get("ready_revisits", 0), reuse_rom=args.reuse_rom)
        result["status"] = next((r["status"] for r in result["vectors"] if not r["verified"]), "PASS")
    except StageFailure as error:
        result.update(status=error.status, detail=error.detail)
    except Exception:
        result.update(status="RUNNER_ERROR", detail=traceback.format_exc())
    finally:
        (folder / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--case", action="append", default=[])
    parser.add_argument("--group", action="append", default=[], help="select declared case groups")
    parser.add_argument("--manifest", type=Path, help="explicit alternate case manifest, e.g. generated differential cases")
    parser.add_argument("--results-dir", type=Path, default=ROOT / "build/results")
    parser.add_argument("--opt", choices=["0", "2"], action="append")
    parser.add_argument("--target", choices=["decb", "rom", "os9", "all"], default="all")
    parser.add_argument("--host-only", action="store_true")
    parser.add_argument("--reuse-rom", action="store_true", help="reuse one emulator per case, reexecuting cartridge CRT for each input")
    parser.add_argument("--overflow-checks", choices=["on", "off"], default="on")
    parser.add_argument("--os9-profile", dest="os9_profiles", action="append", choices=list(PROFILES))
    parser.add_argument("--jobs", type=int, default=4, help="maximum concurrent OS-9 emulators; case compilation also runs in parallel; disk BASIC/ROM stay sequential")
    parser.add_argument("--panic", action="store_true", help="run the separate intentional-panic suite")
    parser.add_argument("--host-rustc", default=str(ROOT / ".tools/bootstrap/bin/rustc"))
    parser.add_argument("--rustc", default=str(ROOT / "build/rust/host/stage1/bin/rustc"))
    parser.add_argument("--clang")
    parser.add_argument("--llvm-library", type=Path, default=ROOT / "build/llvm/lib/libLLVM.so.24.0git", help="library provenance; custom rustc wrappers must actually load this library")
    args = parser.parse_args()
    if args.reuse_rom and args.target != "rom":
        parser.error("--reuse-rom requires --target rom")
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    (ROOT / "build").mkdir(exist_ok=True)
    library = args.llvm_library
    args.llvm_sha256 = hashlib.sha256(library.read_bytes()).hexdigest() if library.exists() else None
    if not args.case and not args.group:
        command([sys.executable, "-m", "unittest", "discover", "-s", ROOT / "tests/unit", "-v"],
                ROOT / "build/unit-tests.log", "RUNNER_ERROR")
    cases = json.loads((args.manifest or ROOT / ("tests/panic.json" if args.panic else "tests/cases.json")).read_text())
    if not args.case and not args.group and not args.panic and not args.manifest:
        cases += json.loads((ROOT / "tests/panic.json").read_text())
    if not args.case and not args.group and not args.host_only:
        command([sys.executable, ROOT / "tools/test_backend.py"],
                ROOT / "build/backend-tests.log", "COMPILE_FAIL")
    selected = [c for c in cases if (not args.case and not args.group) or c["id"] in args.case or set(args.group) & set(c.get("groups", []))]
    unknown_groups = set(args.group) - {g for c in cases for g in c.get("groups", [])}
    if unknown_groups:
        parser.error(f"unknown case groups: {sorted(unknown_groups)}")
    unknown = set(args.case) - {c["id"] for c in selected}
    if unknown:
        parser.error(f"unknown case IDs: {sorted(unknown)}")
    requested = args.os9_profiles or ([name for name, config in PROFILES.items() if config["available"]] if args.target == "all" else ["nitros9-l1"])
    suites = [("host", None)] if args.host_only else (
        [("decb", None), ("rom", None)] + [("os9", name) for name in requested] if args.target == "all" else
        [("os9", name) for name in requested] if args.target == "os9" else [(args.target, None)])
    clang_override = args.clang
    success = True
    for target, profile in suites:
        args.target = target
        args.os9_profile = profile
        report_id = PROFILES[profile]["result_id"] if profile else target
        if profile and not PROFILES[profile]["available"]:
            detail = PROFILES[profile]["reason"]
            print(f"{profile} UNSUPPORTED: {detail}", flush=True)
            path = args.results_dir / (report_id + "-summary.json")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps([dict(target=report_id, status="UNSUPPORTED", detail=detail)], indent=2) + "\n")
            success = False
            continue
        args.clang = clang_override or str(ROOT / ".sources/mc6809/bin" / {"decb": "mc6809-decb-clang", "rom": "mc6809-clang", "os9": "mc6809-os9-clang", "host": "mc6809-clang"}[target])
        results = []
        tasks = [(case, level) for case in selected for level in args.opt or ["0", "2"]]
        # Each task owns a separate directory and boots a private disk copy.
        # CoCo debugger startup remains sequential; OS-9 uses no shared socket.
        def run_task(task):
            return run_case(*task, args)
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as vector_executor:
            args.vector_executor = vector_executor if target == "os9" else None
            with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs if target == "os9" else 1) as pool:
                for (case, level), result in zip(tasks, pool.map(run_task, tasks)):
                    results.append(result)
                    print(f"{report_id:16} {result['status']:22} {case['id']} O{level}", flush=True)
                    if result.get("detail"):
                        print(result["detail"], flush=True)
        name = "host" if args.host_only else report_id
        path = args.results_dir / (name + ("-panic" if args.panic else "") + "-summary.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(results, indent=2) + "\n")
        success &= bool(results) and all(r["status"] == "PASS" for r in results)
    return 0 if success else 1



if __name__ == "__main__":
    sys.exit(main())
