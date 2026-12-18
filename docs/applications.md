# Cargo applications

Build the pinned toolchain first. A `no_std` Cargo package must export a
`staticlib` with `extern "C" fn coco_main() -> u16` and a panic handler.
`examples/minimal` is a working template. The application ABI is deliberately
small; it is not a claim to an arbitrary external C ABI.

```sh
python3 tools/cargo_coco.py --manifest-path examples/minimal/Cargo.toml --target decb --output build/my-disk
python3 tools/cargo_coco.py --manifest-path examples/minimal/Cargo.toml --target rom --release --output build/my-rom
python3 tools/cargo_coco.py --manifest-path examples/minimal/Cargo.toml --target os9 --output build/my-os9
python3 tools/test_applications.py --output build/application-check
python3 tools/test_product_entries.py --application-results build/application-check --output build/product-check
```

The wrapper uses Cargo offline, with the pinned bootstrap compiler for host
queries/build tools and patched rustc for MC6809 code. It reuses the existing
CRT, linker scripts, DECB envelope and EBDT disk writer. The product outputs are
`test.dsk`, `test.rom`, or `test.os9`. A JSON build record labels execution as
NOT_RUN: packaging alone never establishes correctness. The regression command
executes the Cargo-built bodies at debug/release through the existing checked
platform adapters, including OS-9 process/stack/MMU checks. It checks the example's
42 result and, on DECB/ROM, every displayed character. This tests the application
body with a regression entry adapter. `test_product_entries.py` additionally
executes the unchanged packaged products and fingerprints each artifact. DECB
requires every displayed byte and the existing BASIC return strobe; ROM requires
the 42 return, S/DP restoration, stack guard and exact mapped ROM bytes; OS-9
uses the independent native fork/wait supervisor to verify the application's
42 exit code and closed completion file. All six product configurations pass in
`build/product-entries/summary.json`, separately from the body-adapter checks.

The ROM executes without BASIC service calls after firmware launch. Run it with
`~/xroar/bin/xroar -machine coco -load build/my-rom/test.rom`. The disk contains
`TEST.BAS`/`TEST.BIN`; mount it and `RUN"TEST"`. Install the OS-9 module in CMDS
on one of the pinned disks. The example returns 42, which becomes an OS-9 exit
status; a normal shell application will usually return zero on success.

Path dependencies work through normal Cargo compilation. Add
`coco-runtime = { path = "../../crates/coco-runtime" }` with a path appropriate
to your project to use the bounded runtime library. Build scripts can use the pinned host compiler. Proc-macro crates are not
currently supported: the MC6809-only stage1 compiler lacks a matching host
backend/std, and bootstrap proc-macro artifacts have a different compiler
revision. Unsupported target libraries still diagnose compile/link errors. This is restricted no_std Cargo support, not arbitrary
crates.io compatibility or std.

The local Clang driver wrappers in `tools/mc6809-*-clang` select the existing
platform sysroots/runtimes and the newly built patched Clang, avoiding its
release binary's independent backend. `native_cc.py` preserves IR/assembly
artifacts for review. The pinned downloaded Clang remains a bootstrap frontend
fallback while the local compiler is absent.

For allocation and standard I/O, `examples/standard` enables the runtime's alloc
feature and installs `application_runtime!(512,32)`. Its runtime input selects
normal output, panic reporting or OOM reporting. Use --release on Disk BASIC;
its larger debug product exceeds the unchanged BASIC-preserving memory bound.
`tools/test_expanded_services.py` packages and executes the supported variants,
including separate OS-9 stdout/stderr and return-to-BASIC checks. HashMap-enabled
applications built through cargo_coco.py pin the hashbrown dependency to O2 in
dev builds as a workaround for the documented O0 dependency failure.

The launcher also builds `libm` with the release dependency policy (O2, no
overflow checks or debug assertions, no dependency debug information). Dev
builds disable incremental code generation: the current backend cannot lower
some unused wide-integer helpers retained by libm's incremental build. The
application keeps O0 and its debug information. `test_firmware_example.py`
checks both profiles and executes the Cargo products in ROM and Disk BASIC.
