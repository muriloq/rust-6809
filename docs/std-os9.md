# OS-9 / NitrOS-9 standard-library platform

The CoCo std fork can build an independent OS-9 sysroot. It uses the same pinned
Rust frontend, LLVM-MC6809, selected upstream core/alloc/std modules and software
math as the Disk BASIC port. Ordinary programs use `fn main()`, `Vec`, `String`,
maps, formatting and `std::fs`; applications supply no allocator or panic handler.

```sh
python3 tools/setup_os9.py --profile nitros9-l2 --profile tandy-l2
python3 tools/build_std.py --platform os9
python3 tools/rustc_std.py tests/std/main_vec.rs --sysroot build/std-os9/sysroot --output build/os9-hello
python3 tools/test_std_os9.py --output build/std-os9-run --profile nitros9-l2 tandy-l2 --opt 0 2 --jobs 4
```

The output is a native position-independent `.os9` program module. The test
adapter installs it in a private copy of the existing boot `.dsk`, runs the
existing F$Fork/F$Wait supervisor, and requires the child's actual exit status,
completion file, expected stdout/stderr and exact file bytes. It also compares
U, DP, S, code address and CoCo 3 MMU mappings before/after the Rust main entry.
The missing-console-output mutant must finish normally and be rejected.

Tandy Level II changes attributes through `SS.Attr` ($1c). Unlike the current
NitrOS-9 implementation, its `SS.FD` setter can return success without changing
the directory bit. The platform uses `SS.Attr` before deleting an empty
directory; the kernel checks ownership, nonempty directories and volume roots.
The native bridge and Rust error translation preserve `DirectoryNotEmpty`.

The pointer width is 16 bits and byte order is big endian. U and DP identify
the process data area; a realigned stack frame uses Y. This leaves only X for
index addressing in those frames. The OS-9 Rust target first allocates those
index values with LLVM's basic allocator, then uses greedy allocation for the
remaining register classes, at both O0 and O2. O0 still
preserves application MIR O0 and LLVM `optnone`; compact dependencies use Oz.
Unrestricted greedy allocation has a retained pointer-live-across-join failure;
it is not the selected OS-9 policy. Neither this policy nor native C linking claims a
performance improvement.

The existing linker script, CRT, module header and CRC packaging are preserved.
An isolated copy of the pinned script changes only data/BSS/heap alignment and
collects `.noinit` in zero-initialized process storage. Runtime relocations use
those corrected offsets. Regression cases check initialized and BSS objects
aligned to 64 bytes and the fixed 16-byte-aligned Rust arena.

| Area | Platform behavior |
|---|---|
| Allocation | Per-process reclaiming arena, 512 payload bytes by default; configurable with `--heap-bytes` |
| Console | Inherited kernel paths 0/1/2, including redirection; text LF becomes CR; files remain byte exact |
| Files | Kernel open/create, independent cursors, shared dup cursor, seek, append, truncate, metadata, copy, rename and remove |
| Directories | Native RBF hierarchy, iteration, recursive create/remove, current-directory resolution |
| Paths | Native `/dd/...` paths; ASCII, nonempty, less than 128 bytes; invalid names report errors |
| Permissions | Read-only metadata comes from the native descriptor; changing permissions reports `Unsupported` |
| Durability | `sync_all`/`sync_data` report `Unsupported`; std writes are unbuffered and `flush` has no std buffer to drain |
| Termination | Native F$Exit; normal Termination status, panic 101, allocation failure 102; no unwinding |
| Math | Rust libm algorithms; a lazily linked archive of the Rust adapters supplies LLVM's late C math calls |

OS-9 floating-point arithmetic helpers use the pinned toolchain's software `FPO9` module;
the 6809 has no floating-point instructions. The runner provisions that module
when requested by a case. Pure integer entry/alignment/pointer cases explicitly
run without it. Native 6809 byte operations implement IEEE binary32/binary64
comparisons and bit negation/absolute value without FPO9; parser boundary cases
also run without FPO9. Rust math adapters remain ordinary mangled functions on OS-9,
so unused exported C adapters do not force floating-point initialization into
an integer-only program.

Environment/process management, time, synchronization, threads, networking and
unwinding remain excluded. OS pipes, links and backtraces remain unsupported.
Module code, process data, stack and any linked FPO9 module must fit the process
address space. Larger physical CoCo 3 RAM does not remove that address-space
limit. This is a platform fork, not upstream std or arbitrary-crate compatibility.

Available boot profiles are declared in `tests/os9_profiles.json`. Level 3 has
no supported boot image in the pinned sources and remains `UNSUPPORTED`.
Physical CoCo execution has not been performed here.

## Decimal parser execution budget

`float_parse_boundaries64` needs 1,200 simulated seconds, declared explicitly in
its OS-9 test vector. The directory and file-operation integration cases declare 600 simulated
seconds for module loading and disk operations; other CoCo 3 cases retain the
240-second default. All
use the same 60-second host watchdog. These are test execution budgets, not
benchmark measurements or claims about the minimum running time.

The former 240-second limit interrupted the exact decimal conversion near the
normal/subnormal boundary (`2.225073858507201e-308`). A diagnostic copy with
per-vector markers located the slow conversion. Increasing only simulated time
allowed the unchanged test to finish with all explicit IEEE bit expectations.
The regression retains those expectations and runtime input; no decimal
algorithm or backend arithmetic change is used to address this timeout.
The runner records each vector's limits, and the report checks them against
the actual XRoar command line. Missing completion still fails.

The identical-executable control and the qualified O0/O2 run are recorded in
[`std-os9-parser-budget-control-2026-12-14.json`](../tests/results/std-os9-parser-budget-control-2026-12-14.json)
and [`std-os9-parser-timeout-2026-12-14.json`](../tests/results/std-os9-parser-timeout-2026-12-14.json).
The latter verifies seven cases in both optimization modes on NitrOS-9 Level 2
and Tandy OS-9 Level 2: 28 host and 28 target executions. Both profiles also
reject a program whose console output has deliberately been suppressed.

Reproduce the focused suite with the normal XRoar executable:

```sh
python3 tools/test_std_os9.py --output build/os9-parser-check --cases float_parse_boundaries32 float_parse_boundaries64 os9_float_compare float_ieee float_fma64 collections_tree main_vec --profile nitros9-l2 tandy-l2 --opt 0 2 --jobs 4
python3 tools/report_std_os9.py build/os9-parser-check --output build/os9-parser-check-report.json
```

The [2026-12-14 qualification](std-qualification-2026-12-14.md) verifies all 42
cases at O0/O2 on NitrOS-9 Level II and Tandy OS-9 Level II: 168 host and 168
target configurations. Failed bring-up runs and minimized LLVM inputs remain
retained; the final report identifies the successful complete campaign.
