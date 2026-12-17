#!/usr/bin/env python3
"""Run the pinned ABI Cafe C/Rust corpus on the MC6809 CoCo cartridge target."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import fcntl
from fnmatch import fnmatchcase
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import urllib.request

from coco import CoCo, RunnerError
from smoke import StageFailure, command, compile_rom_sources, link_rom, symbols

ROOT = Path(__file__).resolve().parents[1]
REVISION = "94d38030419eb00a1ba80e5e2b4d763dcee58db4"
ARCHIVE_SHA256 = "570364947b2a18609fa88a32909e952495aab1866a210143ffd625ea9fbb3f4f"
PATCH = ROOT / "patches/abi-cafe-mc6809.patch"
ADAPTER = ROOT / "tests/adapters/abi_cafe.c"
CONTROLS = ROOT / "tests/abi-cafe"
BOOTSTRAP = ROOT / ".tools/bootstrap/bin"
SDK = ROOT / ".sources/mc6809/bin"
LOCAL_LLVM = ROOT / "build/llvm"
RUST = ROOT / "build/rust/host/stage1/bin/rustc"
SYSROOT = ROOT / "build/sysroot"
TARGET = ROOT / "targets/mc6809-unknown-none.json"
C_COMPILERS = {"upstream": SDK / "mc6809-clang", "local": ROOT / "tools/mc6809-clang"}
PAIRS = tuple((caller, callee) for caller in ("rust", "upstream", "local")
              for callee in ("rust", "upstream", "local") if (caller, callee) != ("rust", "rust"))
TRACE_CAPACITY = 4096
UNSUPPORTED_C_TYPES = re.compile(r"\b(?:__int128(?:_t)?|__uint128_t|_Float16|_Float128|__float128)\b")


class TraceLimit(RunnerError):
    """The cartridge ran out of space for its callback records."""


def write_json(path, data):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=2) + "\n")
    temp.replace(path)


def fingerprint(path):
    with path.open("rb") as contents:
        digest = hashlib.file_digest(contents, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else None
        if digest is None:
            contents.seek(0)
            hasher = hashlib.sha256()
            for chunk in iter(lambda: contents.read(1024 * 1024), b""):
                hasher.update(chunk)
            digest = hasher.hexdigest()
    return {"path": str(path.resolve()), "sha256": digest}


def clean_env():
    return {key: value for key, value in os.environ.items()
            if key not in ("LD_PRELOAD", "LD_LIBRARY_PATH")}


def host_env():
    return dict(clean_env(), PATH=str(BOOTSTRAP) + os.pathsep + os.environ["PATH"])


def setup(cache):
    cache.mkdir(parents=True, exist_ok=True)
    install = cache / (REVISION + "-" + fingerprint(PATCH)["sha256"][:12])
    binary = install / "abi-cafe"
    with (cache / "setup.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if binary.is_file():
            return binary
        install.mkdir(exist_ok=True)
        archive = cache / (REVISION + ".tar.gz")
        if not archive.exists():
            partial = archive.with_suffix(".download")
            url = f"https://codeload.github.com/Gankra/abi-cafe/tar.gz/{REVISION}"
            with urllib.request.urlopen(url, timeout=90) as source, partial.open("wb") as target:
                shutil.copyfileobj(source, target)
            if fingerprint(partial)["sha256"] != ARCHIVE_SHA256:
                raise RunnerError("ABI Cafe archive checksum mismatch")
            partial.replace(archive)
        if fingerprint(archive)["sha256"] != ARCHIVE_SHA256:
            raise RunnerError("cached ABI Cafe archive checksum mismatch")
        with tempfile.TemporaryDirectory(dir=install, prefix="build-") as stage:
            source = Path(stage)
            subprocess.run(["tar", "-xf", archive, "--strip-components=1", "-C", source], check=True)
            subprocess.run(["git", "apply", PATCH], cwd=source, check=True)
            env = dict(host_env(), CARGO_HOME=str(cache / "cargo-home"))
            with (install / "build.log").open("w") as log:
                subprocess.run([BOOTSTRAP / "cargo", "build", "--locked", "-j", "4"],
                               cwd=source, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
            shutil.copy2(source / "target/debug/abi-cafe", install / "abi-cafe.tmp")
            (install / "abi-cafe.tmp").replace(binary)
    return binary


def host_run(binary, directory, phase):
    env = dict(host_env(), ABI_CAFE_MC6809_DIRECTORY=str(directory))
    with (directory / f"{phase}.log").open("w") as log:
        subprocess.run([binary, "--disable-builtin-rules", "--add-tests", CONTROLS],
                       cwd=directory, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)


def compile_object(source, obj, compiler, level, log):
    opt = f"-O{level}"
    if compiler == "rust":
        patched_source = obj.with_suffix(".rs")
        # The generated edition-2021 crate only needs core on the target.
        patched_source.write_text("#![no_std]\n" + source.read_text() + """
extern "C" { fn abi_panic() -> !; }

#[panic_handler]
fn abi_cafe_panic(_: &core::panic::PanicInfo<'_>) -> ! {
    unsafe { abi_panic() }
}
""")
        args = [RUST, "-Zunstable-options", "--edition=2021", "--crate-type=rlib",
                "--crate-name", obj.stem, "--target", TARGET, "--sysroot", SYSROOT,
                "-Cpanic=abort", f"-Copt-level={level}", "-Ccodegen-units=1",
                "--emit=obj", patched_source, "-o", obj]
        env = dict(clean_env(), RUSTC_BOOTSTRAP="1")
    else:
        args = [C_COMPILERS[compiler], "-mcpu=mc6809", opt, "-fno-pic", "-fno-pie",
                "-ffunction-sections", "-fdata-sections", "-mllvm", "-verify-machineinstrs",
                "-c", source, "-o", obj]
        env = clean_env()
    command(args, log, "COMPILE_FAIL", env=env)


def decode_trace(raw, case):
    sides = [{}, {}]
    started = set()
    pos = 0
    while pos < len(raw):
        if len(raw) - pos < 6:
            raise RunnerError("truncated trace header")
        kind, side, index, size = struct.unpack_from(">BBHH", raw, pos)
        pos += 6
        if side > 1 or size > len(raw) - pos:
            raise RunnerError("invalid trace record")
        if kind == 0 and size == 0 and side not in started and index == case["index"]:
            started.add(side)
        elif kind == 1 and size and side in started and index not in sides[side]:
            sides[side][index] = list(raw[pos:pos + size])
        else:
            raise RunnerError("unexpected or duplicate trace record")
        pos += size
    fields = set(case["fields"])
    if started != {0, 1} or any(set(side) != fields for side in sides):
        raise RunnerError(f"incomplete trace, expected {sorted(fields)}, got {[sorted(s) for s in sides]}")
    return {"index": case["index"], "caller": sides[0], "callee": sides[1]}


def run_rom(folder, case):
    labels = symbols(folder / "program.map")
    with CoCo(folder / "test.rom", folder / "xroar.log", "rom", startup_poll=0.005) as machine:
        remote = machine.remote
        if "abi_panic" in labels:
            remote.breakpoint(labels["abi_panic"])
        try:
            remote.until(labels["rom_complete"])
        except RunnerError:
            if remote.registers()["pc"] == labels.get("abi_panic"):
                raise RunnerError("Rust panic handler reached") from None
            raise
        regs = remote.registers()
        if regs["s"] != 0x3d00 or regs["dp"] != 0x20:
            raise RunnerError("call did not restore the cartridge stack or direct page")
        if remote.read(0x3500, 16) != b"\xa5" * 16:
            raise RunnerError("stack guard was overwritten")
        if remote.read(labels["abi_done"], 2) != b"\x60\x0d":
            raise RunnerError("missing completion marker")
        fault = remote.read(labels["abi_fault"], 1)
        if fault == b"\x02":
            raise TraceLimit(f"callback trace exceeded {TRACE_CAPACITY} bytes")
        if fault != b"\0":
            raise RunnerError("callback rejected a record")
        count = int.from_bytes(remote.read(labels["abi_trace_used"], 2), "big")
        if count > TRACE_CAPACITY:
            raise RunnerError("invalid callback trace length")
        raw = remote.read(labels["abi_trace"], count)
    (folder / "trace.bin").write_bytes(raw)
    write_json(folder / "trace.json", decode_trace(raw, case))


def variant_name(caller, callee):
    return f"{caller}-to-{callee}"


def run_case(suite, case, index, pairs, levels, runtime, negative_control):
    case_dir = suite / "cases" / f"{index:04}"
    case_dir.mkdir(parents=True)
    cached = {}
    traces = {}
    links = {}
    results = []
    variants = [(caller, callee, level, False) for caller, callee in pairs for level in levels]
    if negative_control and case["test"] == "mc6809-controls" and case["function"] == "scalar":
        variants.append(("rust", "upstream", "0", True))
    for caller, callee, level, negative in variants:
        folder = case_dir / (variant_name(caller, callee) + f"-O{level}" + ("-negative" if negative else ""))
        folder.mkdir()
        result = {"test": case["test"], "function": case["function"], "index": case["index"],
                  "caller": caller, "callee": callee, "optimization": level,
                  "negative_control": negative, "artifact": str(folder.relative_to(suite))}
        objects = []
        stage = "COMPILE_FAIL"
        try:
            for role, compiler in (("caller", caller), ("callee", callee)):
                language = "rust" if compiler == "rust" else "c"
                spec = case["sources"][f"{language}-{role}"]
                if "error" in spec:
                    stage = "UNSUPPORTED" if spec["unsupported"] else "GENERATE_FAIL"
                    raise RunnerError(spec["error"])
                source = suite / spec["path"]
                if language == "c" and UNSUPPORTED_C_TYPES.search(source.read_text()):
                    stage = "UNSUPPORTED"
                    raise RunnerError("C type outside the pinned MC6809 ABI profile")
                mutate = negative and role == "callee"
                if mutate:
                    marker = "write_val(CALLEE_VALS, 0, first);"
                    contents = source.read_text()
                    if contents.count(marker) != 1:
                        raise RunnerError("negative control observation anchor missing")
                    source = folder / "negative.c"
                    source.write_text(contents.replace(marker, "first ^= 1;\n    " + marker))
                cache_key = (compiler, role, level, mutate)
                if cache_key not in cached:
                    obj = case_dir / f"{compiler}_{role}_o{level}{'_negative' if mutate else ''}.o"
                    try:
                        compile_object(source, obj, compiler, level, obj.with_suffix(".log"))
                    except (RunnerError, StageFailure, subprocess.SubprocessError) as error:
                        cached[cache_key] = str(error)
                    else:
                        cached[cache_key] = obj
                obj = cached[cache_key]
                if isinstance(obj, str):
                    raise RunnerError(obj)
                objects.append(obj)
            stage = "LINK_FAIL"
            link_key = (level, tuple(fingerprint(obj)["sha256"] for obj in objects))
            libraries = SYSROOT / "lib/rustlib/mc6809-unknown-none/lib"
            try:
                if link_key in links:
                    exemplar = links[link_key]
                    for filename in ("program.map", "cartridge.elf", "cartridge.bin", "test.rom"):
                        os.link(exemplar / filename, folder / filename)
                    result["identical_objects_link"] = str(exemplar.relative_to(suite))
                else:
                    link_rom(folder, libraries, [*runtime, objects[1], objects[0]])
                    links[link_key] = folder
            except (RunnerError, StageFailure) as error:
                log = folder / "link.log"
                if "overflow" in str(error).lower() or (log.exists() and re.search(
                        r"exceed ROM|overlaps stack guard|overflowed by|cartridge exceeds", log.read_text())):
                    stage = "SIZE_LIMIT"
                raise
            stage = "EMULATOR_FAIL"
            memory = symbols(folder / "program.map")
            trace_key = (fingerprint(folder / "test.rom")["sha256"],
                         tuple(memory[name] for name in
                               ("rom_complete", "abi_done", "abi_fault", "abi_trace_used", "abi_trace")))
            if trace_key in traces:
                exemplar = traces[trace_key]
                for filename in ("trace.bin", "trace.json"):
                    shutil.copyfile(exemplar / filename, folder / filename)
                result["identical_rom_run"] = str(exemplar.relative_to(suite))
            else:
                run_rom(folder, case)
                traces[trace_key] = folder
            result["status"] = "CHECK_PENDING"
        except TraceLimit as error:
            result.update(status="TRACE_LIMIT", detail=str(error))
        except TimeoutError as error:
            result.update(status="TIMEOUT", detail=str(error))
        except (OSError, RunnerError, StageFailure, subprocess.SubprocessError, ValueError) as error:
            result.update(status=stage, detail=str(error))
        write_json(folder / "result.json", result)
        results.append(result)
    return results


def select(case, patterns):
    return not patterns or any(fnmatchcase(case["test"], pattern) or
                               fnmatchcase(f"{case['test']}::{case['function']}", pattern) for pattern in patterns)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="new output directory")
    parser.add_argument("--case", action="append", default=[], help="test or test::function glob")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--level", action="append", choices=("0", "2"))
    parser.add_argument("--pair", action="append", choices=[variant_name(*pair) for pair in PAIRS])
    parser.add_argument("--abi-cafe-bin", type=Path, help="prebuilt ABI Cafe with the pinned MC6809 patch")
    options = parser.parse_args()
    if options.jobs < 1:
        parser.error("--jobs must be positive")
    suite = options.output.resolve()
    suite.mkdir(parents=True, exist_ok=False)
    binary = options.abi_cafe_bin.resolve() if options.abi_cafe_bin else setup(ROOT / "build/abi-cafe/tool")
    compiler_paths = {
        "upstream_clang": C_COMPILERS["upstream"], "local_clang": LOCAL_LLVM / "bin/clang",
        "local_llvm": LOCAL_LLVM / "lib/libLLVM.so.24.0git", "rustc": RUST,
        "linker": SDK / "ld.lld", "xroar": Path(os.environ.get("XROAR", "~/xroar/bin/xroar")).expanduser(),
    }
    provenance = {role: fingerprint(path) for role, path in compiler_paths.items()}
    for role in ("upstream_clang", "local_clang", "rustc"):
        provenance[role]["version"] = subprocess.check_output(
            [compiler_paths[role], "--version"], text=True, env=clean_env()).strip()
    write_json(suite / "provenance.json", {
        "abi_cafe_revision": REVISION, "host_executable": fingerprint(binary),
        "port_patch": fingerprint(PATCH), "compiler": provenance, "value_generator": "graffiti",
        "adapter": fingerprint(ADAPTER), "trace_capacity": TRACE_CAPACITY,
        "adapter_optimization": "s",
    })
    host_run(binary, suite, "export")
    inventory = json.loads((suite / "inventory.json").read_text())
    chosen = [(index, case) for index, case in enumerate(inventory) if select(case, options.case)]
    if not chosen:
        parser.error("no corpus functions match --case")
    pairs = [pair for pair in PAIRS if not options.pair or variant_name(*pair) in options.pair]
    levels = list(dict.fromkeys(options.level or ["0", "2"]))
    negative_control = ("rust", "upstream") in pairs and "0" in levels
    folder = suite / "runtime"
    folder.mkdir()
    runtime = compile_rom_sources(
        folder, "s", str(C_COMPILERS["local"]),
        [ROOT / "runtime/cartridge.S", ADAPTER, ROOT / "runtime/mulhi.c"], patched_c=True)
    results = []
    pending = []
    with ThreadPoolExecutor(max_workers=options.jobs) as pool:
        def worker(item):
            return run_case(suite, item[1], item[0], pairs, levels, runtime, negative_control)
        for count, batch in enumerate(pool.map(worker, chosen), 1):
            results.extend(batch)
            if count % 20 == 0 or count == len(chosen):
                print(f"{count}/{len(chosen)} functions compiled and run", flush=True)
                write_json(suite / "progress.json", {"finished_functions": count,
                                                    "results": dict(Counter(r["status"] for r in results))})
    for result in results:
        if result["status"] == "CHECK_PENDING":
            pending.append(result)
    if pending:
        write_json(suite / "check-requests.json", [
            {"test": row["test"], "caller": "rustc" if row["caller"] == "rust" else "clang",
             "callee": "rustc" if row["callee"] == "rust" else "clang",
             "trace": row["artifact"] + "/trace.json"} for row in pending
        ])
        host_run(binary, suite, "check")
        checks = json.loads((suite / "checks.json").read_text())
        for row, check in zip(pending, checks, strict=True):
            passed = check["all_passed"]
            row["check"] = check
            if row["negative_control"]:
                row["status"] = "CONTROL_PASS" if not passed else "CONTROL_FAIL"
            else:
                row["status"] = "PASS" if passed else "ABI_MISMATCH"
            write_json(suite / row["artifact"] / "result.json", row)
    totals = Counter(row["status"] for row in results)
    write_json(suite / "summary.json", {"inventory_functions": len(inventory), "selected_functions": len(chosen),
                                      "totals": dict(totals), "results": results})
    print(json.dumps(dict(totals)), flush=True)
    for role, path in compiler_paths.items():
        if fingerprint(path)["sha256"] != provenance[role]["sha256"]:
            raise RunnerError(f"{role} changed during campaign; rerun with stable compiler binaries")
    return int(not totals["PASS"] or bool(set(totals) - {"PASS", "CONTROL_PASS", "UNSUPPORTED"}))


if __name__ == "__main__":
    raise SystemExit(main())
