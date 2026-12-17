# Shared core for no_std and std

The normal `build.py` and both std builders now install **the same libcore.rlib
bytes for a given target**. This enables the existing Rust core f32/f64 parser
and formatter in freestanding programs. It does not make every core API or
arbitrary executable fit every CoCo memory layout.

## Build and execution gate

With the pinned compiler/LLVM and SDK already installed:

```sh
python3 tools/build.py --core-only
python3 tools/build_std.py --platform decb
python3 tools/build_std.py --platform os9
python3 tools/test_unified_core.py --no-build --output build/shared-core-new --jobs 2
```

Alternatively, `test_unified_core.py --output FRESH_DIRECTORY` rebuilds the three
sysroots before qualification. The available full smoke command includes this
qualification as well as the existing std/storage/profile regressions:

```sh
python3 tools/ci.py smoke --output build/shared-core-smoke-new --jobs 2
```

Every output directory must be fresh. The toolchain revision remains pinned by
`toolchain.lock.json`; neither rustc nor the LLVM backend was replaced.

## One core artifact per target

`tools/core_sysroot.py` prepares pinned, patched upstream core and caches an
artifact under `build/core/<target>/`. The cache key includes Rust/LLVM compiler
bytes, target description, toolchain lock, Rust source files, preparation tools
and the OS-error registration shim. Artifact/prepared-source corruption triggers
a rebuild. A per-target file lock serializes cache writers. Generated source
preparation leaves `.sources/rust/library/core` unchanged.

The common configuration uses aborting panic, Oz, `optimize_for_size`, the existing
exact-decimal fallback and serialized OS-error hooks. `no_fp_fmt_parse` is no
longer passed. The OS hook remains at its default until a runtime registers its
functions; this does not add OS calls to bare-metal programs. Registration is
single-threaded and is not an IRQ-safe synchronization implementation.

The resulting artifact and `core-build.json` are installed in:

- `build/sysroot/lib/rustlib/<target>/lib/` for freestanding builds;
- `build/std/sysroot/lib/rustlib/mc6809-unknown-decb/lib/` for Disk BASIC std;
- `build/std-os9/sysroot/lib/rustlib/mc6809-unknown-os9/lib/` for OS-9 std.

Target-specific code generation still matters: ROM, DECB and OS-9 need their own
artifacts. The equality assertion is **std versus no_std for the same target**,
not one binary reused across different ABIs/relocation models. Alloc uses the
matching size configuration; its platform I/O adaptations remain separate.

`tools/build_core_builtins.py` also shares the div10 and byte-based IEEE
sign/comparison helpers. It derives a private SDK archive, renames only the old
SDK definitions that are replaced, and preserves other operations sharing those
objects. The original SDK archive is never edited. The existing C/assembly
helper filenames retain their historical `std_os9_float` names, but those
helpers do not depend on Rust std or BASIC/OS services. Tests verify they belong
to the shared archive rather than surviving as stale std-only archive members.
Compiler-support archive bundling remains appropriate to each final-link path;
it is not the same operation as building core.

## New execution matrix

The [cases and literal input/output vectors](../tests/core_float.json) are shared
between the x86 host and CoCo. Rustc remains the frontend. No parser or decimal
formatter was substituted for Rust core.

| Executable profile | f32/f64 parsing | f32/f64 formatting |
| --- | --- | --- |
| CoCo cartridge, original 16 KiB ROM window | Verified at O2 | Does not fit this window |
| Standard Disk BASIC load region | Verified at O0/O2 | Qualified on the larger OS-9 profile instead |
| CoCo 3, NitrOS-9 Level 2 | Verified at O0/O2 | Verified at O0/O2 |

Each parser retains the 21 decimal strings and exact IEEE expectations from the
existing std boundary corpus, including signed zero, subnormals, maximum finite,
overflow, underflow and ties, plus all fifteen NaN/infinity/invalid strings.
Binary64 returns each 32-bit half independently: all 64 bits are checked, not a
checksum. Inputs choose the string, offset and result mode at runtime.

Formatting uses `core::fmt::Write` into a fixed stack buffer, with exact strings
for signed zero, quarter-value rounding ties, negative values, infinities and
NaN. Length and each four-byte output chunk, including final zero padding, are
separate expected results. No allocator or std entry is used.

Only runtime/panic adapters are compiled for size. The numerical Rust O0 body
retains LLVM `optnone`, checked in retained IR. LTO discards unused code; it does
not turn the numerical O0 body into an optimized test. The linker, cartridge
format, DECB disk packaging, OS-9 module/supervisor and result protocols are the
existing ones. Memory limits were not enlarged.

The verified matrix contains **14 configurations and 556 target vectors**. The complete smoke passes all **19 stages**, including
189 Python tests and 16 arena tests. The separate existing ROM campaign passes
190 configurations / 4,418 vectors unchanged.

The qualification auditor checks source/vector snapshots, every result,
completion through the shared runner, current Rust/LLVM dependencies, executed
core/runtime hashes, no_std entry source, absence of libstd linkage, adapter
configuration and same-target core identity. A binary merely being generated
never counts as a passing execution.

The first non-LTO ROM attempts were rejected for size. LTO made both parsers
fit, while the complete formatting routines still exceeded the ROM window.
Initial O0 Disk BASIC builds retained unused panic-formatting paths and also
exceeded their original region. Separating the panic adapter and compiling the
native transport at Oz allowed the same numerical body/vectors to fit. Failed
attempts remain under `build/core-float-*-first`, `build/core-float-rom-lto` and
`build/core-unify-qualification*`; they are not counted as successes.

[Qualification](../tests/results/unified-core-2026-12-14.json),
[existing ROM regression](../tests/results/unified-core-rom-regression-2026-12-14.json),
[IEEE comparator regression](../tests/results/unified-core-fp-compare-2026-12-14.json)
and [full smoke](../tests/results/unified-core-smoke-2026-12-14.json) record the
verified configurations and evidence roots. Generated application assembly is in
each case's `regression.s`, beside LLVM IR, linker map and diagnostics.

## Remaining limits

This is still a restricted Rust port. Unlisted intrinsics/layouts need further
qualification. The reproduced inlined arena/aligned-frame allocator failure is
[fixed with permanent regressions](os9-aligned-frames.md). Rust inline assembly
beyond its initial supported subset, broader IRQ/FIRQ ownership and physical
hardware validation remain separate work. Native core atomics are available on
DECB only; OS-9 keeps them disabled. Binary128 still has its documented four arithmetic
operations; this change does not qualify its comparisons, conversions, square
root, FMA or text formatting. The optional wider software atomics/Arc provider
is qualified separately in [its provider scope](atomics-and-arc.md); threads and unwinding
remain unsupported.
The larger standard-library services remain an optional platform layer.

The [consolidated no_std gate](no-std-qualification.md) refreshes core/alloc,
checks shared core identity and audits API qualification gaps on the active
HDB-DOS/NitrOS-9 I/II scope.
