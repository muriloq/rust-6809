#!/usr/bin/env python3
"""Build LLVM, the patched rustc, and target core from pinned local sources."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
LLVM_LIBRARY = Path(os.environ.get("COCO_LLVM_LIBRARY", ROOT / "build/llvm/lib/libLLVM.so.24.0git")).resolve()
sys.path.insert(0, str(ROOT / "tools"))
from setup import run
from build_f128 import build as build_f128


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--core-only", action="store_true")
    parser.add_argument("--target", choices=["decb", "rom", "os9", "all"], default="all")
    args = parser.parse_args()
    env = dict(os.environ, PATH=str(ROOT / ".tools/venv/bin") + os.pathsep + os.environ["PATH"],
               CARGO_HOME=str(ROOT / ".tools/cargo"))
    rust = ROOT / ".sources/rust"
    if not args.core_only:
        run([sys.executable, ROOT / "tools/patch_rust.py"])
        run([sys.executable, ROOT / "tools/patch_llvm.py"])
        run([ROOT / ".tools/venv/bin/cmake", "-S", ROOT / ".sources/llvm/llvm", "-B", ROOT / "build/llvm", "-G", "Ninja",
             "-DCMAKE_BUILD_TYPE=Release", "-DLLVM_TARGETS_TO_BUILD=", "-DLLVM_EXPERIMENTAL_TARGETS_TO_BUILD=MC6809",
             "-DCMAKE_CXX_FLAGS_RELEASE=-O1 -DNDEBUG", "-DCMAKE_C_FLAGS_RELEASE=-O1 -DNDEBUG",
             "-DLLVM_BUILD_LLVM_DYLIB=ON", "-DLLVM_LINK_LLVM_DYLIB=ON", "-DLLVM_ENABLE_ASSERTIONS=OFF",
             "-DLLVM_ENABLE_PROJECTS=clang",
             "-DCLANG_ENABLE_CIR=OFF", "-DCLANG_ENABLE_STATIC_ANALYZER=OFF",
             "-DLLVM_APPEND_VC_REV=OFF",
             "-DLLVM_INCLUDE_TESTS=OFF", "-DLLVM_INCLUDE_EXAMPLES=OFF", "-DLLVM_INCLUDE_BENCHMARKS=OFF",
             "-DLLVM_ENABLE_TERMINFO=OFF", "-DLLVM_ENABLE_ZSTD=OFF", "-DLLVM_ENABLE_LIBXML2=OFF"], env=env)
        run([ROOT / ".tools/venv/bin/ninja", "-C", ROOT / "build/llvm", f"-j{args.jobs}", "LLVM", "llvm-config", "llc", "clang"], env=env)
        # llvm-config uses the installed compatibility name, which this LLVM
        # snapshot's build target does not create until installation.
        alias = ROOT / "build/llvm/lib/libLLVM-24git.so"
        if not alias.exists():
            alias.symlink_to("libLLVM.so.24.0git")
        (rust / "bootstrap.toml").write_text(f'''change-id = "ignore"
[build]
build-dir = "{ROOT}/build/rust"
rustc = "{ROOT}/.tools/bootstrap/bin/rustc"
cargo = "{ROOT}/.tools/bootstrap/bin/cargo"
submodules = false
extended = false
docs = false
jobs = {args.jobs}
[llvm]
download-ci-llvm = false
link-shared = true
[rust]
llvm-tools = false
channel = "dev"
download-rustc = false
debuginfo-level = 0
incremental = true
codegen-units = 64
[target.x86_64-unknown-linux-gnu]
llvm-config = "{ROOT}/build/llvm/bin/llvm-config"
llvm-has-rust-patches = false
''')
        run([sys.executable, rust / "x.py", "build", "--stage", "1", "compiler/rustc"], env=env)
    compiler = ROOT / "build/rust/host/stage1/bin/rustc"
    compiler_lib = compiler.parent.parent / "lib"
    soname = compiler_lib / "libLLVM.so.24.0git"
    if not soname.exists():
        if soname.is_symlink():
            soname.unlink()
        soname.symlink_to(os.path.relpath(ROOT / "build/llvm/lib/libLLVM.so.24.0git", compiler_lib.resolve()))
    sysroot = ROOT / "build/sysroot"
    env["RUSTC_BOOTSTRAP"] = "1"
    names = {"decb": "mc6809-unknown-decb", "rom": "mc6809-unknown-none", "os9": "mc6809-unknown-os9"}
    selected = ["decb", "rom", "os9"] if args.target == "all" else [args.target]
    for target in [names[name] for name in selected]:
        quad_archive = build_f128("os9" if target.endswith("os9") else "rom", jobs=args.jobs)
        directory = sysroot / "lib/rustlib" / target / "lib"
        directory.mkdir(parents=True, exist_ok=True)
        import shutil
        if not target.endswith("none"):
            from platform_services import build as build_services
            shutil.copyfile(build_services(ROOT/"build/platform"/target,"os9"if target.endswith("os9")else"decb"),directory/"libcoco_platform.a")
        from core_sysroot import install
        install(target,directory)
        from build_core_builtins import build as build_builtins
        import shutil
        shutil.copyfile(build_builtins(ROOT/'build/core-builtins'/target,'os9' if target.endswith('os9') else 'rom'),directory/'libcoco_builtins.a')
        # Bind Rust's expected sysroot crate to the upstream native helper
        # archive. The rlib bundles the real implementations, not placeholder
        # Rust definitions or functions that return canned values.
        run([compiler, "-Zunstable-options", "--crate-name", "compiler_builtins", "--edition=2024", "--crate-type=rlib",
             "--target", ROOT / "targets" / (target + ".json"), "--sysroot", sysroot,
             "-Cpanic=abort", "-Copt-level=2", "-Lnative=" + str(ROOT / ".sources/mc6809/lib/clang/24/lib" / ("mc6809-unknown-os9" if target.endswith("os9") else "mc6809-unknown-unknown")),
             "-Lnative=" + str(quad_archive.parent), "-Lnative="+str(directory), "--cfg", "coco_fast_div10",
             "--out-dir", directory, ROOT / "runtime/native_builtins.rs"], env=env)
        run([compiler, "-Zunstable-options", "--crate-name", "alloc", "--edition=2024", "--crate-type=rlib",
             "--target", ROOT / "targets" / (target + ".json"), "--sysroot", sysroot,
             "-Cpanic=abort", "-Copt-level=z", "--cfg", 'feature="optimize_for_size"', "-Zforce-unstable-if-unmarked",
             "--out-dir", directory, rust / "library/alloc/src/lib.rs"], env=env)
    paths = [compiler, ROOT / "patches/rustc-mc6809.patch", ROOT / "patches/llvm-mc6809-rust.patch", ROOT / "toolchain.lock.json",
             LLVM_LIBRARY, ROOT / "runtime/native_builtins.rs", ROOT / "runtime/int128.rs", Path(__file__), ROOT/"tools/core_sysroot.py", ROOT/"tools/build_core_builtins.py", ROOT/"tools/compact_float_parse.py", ROOT/"runtime/std_core_os_functions.rs", ROOT/"runtime/std_os9_float.c", ROOT/"runtime/std_os9_float.S", ROOT/"runtime/core_atomics_decb.c",
             ROOT / "runtime/core_decimal128.rs", ROOT / "runtime/f128.c", ROOT / "runtime/f128.h",
             ROOT / "runtime/softfloat/SOURCES.json", ROOT / "crates/coco-runtime/src/wide.rs",
             *sorted((sysroot / "lib/rustlib").glob("*/lib/*.rlib")), *sorted((sysroot / "lib/rustlib").glob("*/lib/core-build.json")), *sorted((sysroot / "lib/rustlib").glob("*/lib/libcoco_builtins.a")), *sorted((sysroot / "lib/rustlib").glob("*/lib/libcoco_platform.a"))]
    from platform_services import sources as service_sources
    paths += [ROOT/name for platform in ("decb","os9") for name in service_sources(platform)]+[ROOT/"tools/platform_services.py",ROOT/"runtime/decb_fs.c",ROOT/"runtime/decb_fs.h",ROOT/"runtime/os9_permissions.h"]
    hashes = {}
    for path in paths:
        digest = hashlib.sha256()
        with path.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
        hashes[str(path.relative_to(ROOT))] = digest.hexdigest()
    (ROOT / "build/build-info.json").write_text(json.dumps(hashes, indent=2) + "\n")


if __name__ == "__main__":
    main()
