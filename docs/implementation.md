# Implementation and verification notes

## Baseline and integration choice

This workspace began as an empty Git repository: there was no compiler, selected backend, build script, or test command to run here. The existing EBDT CoCo pipeline was inspected separately. Its disk writer/reader, DECB executable envelope, local firmware, and XRoar/GDB execution approach were reused. Its game and loader were not redesigned.

The user selected Mark Murray's LLVM-MC6809 fork. A separate rustc codegen backend could lower monomorphized MIR directly and avoid building LLVM, but would need its own instruction selection, legalization, register allocation, assembler integration, ABI, and helpers. Integrating the selected LLVM target requires building a pinned rustc against a nonstandard LLVM snapshot and maintaining compatibility patches. It reuses the fork's working assembler, linker, target lowering, native runtime, and OS-9 module writer. This implementation takes that path. Rust's parsing, type/borrow checking, monomorphization, layout, and LLVM IR generation remain rustc's.

The lock file pins both compiler revisions and downloaded archives. `setup.py` installs local tools; `build.py` applies reproducible source patches, builds the MC6809-only LLVM library, builds rustc stage1 against it, and compiles restricted upstream core plus the native compiler-rt binding for all three targets. There is no Rust-to-C translation or custom Rust parser.

## Backend fixes with permanent regressions

| Problem discovered during bring-up | Implementation and regression |
| --- | --- |
| Rust did not initialize the MC6809 LLVM component | Register the component; actual custom-target compilation checks registration |
| Aggregate and special indirect C arguments differed from Clang | Target ABI classifier distinguishes Rust indirect arguments, C byval/sret, and forced indirect arguments; IR checks, independent C aggregate roundtrip |
| Optimizers exposed odd-width integers missing legalizer rules | Widen bitwise/compare/constant/freeze/PHI operations; `tests/compiler/odd-width.ll` |
| Original 6809 word logical operations failed selection at O0 | Decompose to bytes; computed-word IR probe and executed bitwise/rotation cases |
| Multiply-high i64 operations had no lowering | Real compiler-rt-style partial-product helpers; signed/unsigned boundary vectors on host and CoCo |
| Carry flags were lost through boolean copies/PHIs | Capture phantom flags at their producer for scalar i1; overflow IR probes and execution cases |
| GDB could attach during or after the input breakpoint | Wait for a CPU single-step acknowledgement and keep the ready entry reachable until inputs arrive; delayed-attach constant case revisits it three times, plus protocol unit checks and a 100-execution replay |
| Direct raw ROM linking put initialized data at RAM file offsets | Link ELF with explicit load addresses, then objcopy; poisoned initialized-static/BSS execution cases |
| OS-9 realigned frames left only one usable index register | Store pointer words through D/RS; save indirect targets before X argument copies; compute pointer offsets through a CC-preserving word pseudo; avoid two-address auto-increment fusion in these frames. Minimal IR and an executed aligned-frame/function-pointer case |
| Unoptimized core paths retained freestanding abort references | Explicit abort/_exit native trap binding, distinct from expected Rust panic; O0 CRC link and execution regression |
| Initial OS-9 run stopped before final floppy writes completed | Increase the simulated-time budget to 120 seconds while retaining the 30-second wall limit and strict completion checks; preserve the failed disks with correct output/exit status but incomplete sentinels |
| Assembly ABI probe used an absolute call in an OS-9 module | Use LBSR for OS-9 and keep U fixed as the process data base; the independent assembly ABI case passes at O0/O2 on all three targets |

Focused checks inspect IR/layout, scalar extension, aggregate placement, forced indirect arguments, runtime arithmetic, pointer width, static byte order, emitted instruction subset, assembly reassembly, and unsupported inline-assembly diagnostics. Execution tests additionally check ABI preservation and restored stack pointers. Pipeline unit tests distinguish stale/missing/wrong results, checksum errors, timeouts, compilation failures, and unsupported capabilities. Assertions are structural or behavioral, rather than complete assembly snapshots.

The intentional-panic verifier also requires the Rust panic marker. An unrelated CPU trap with the same broad status category cannot satisfy an expected Rust panic; a permanent unit regression enforces this.

## Available execution suite

`python3 tools/smoke.py` runs the available suite in milestone order: Disk BASIC, cartridge ROM, then five available OS-9 profiles on CoCo 1/2 and CoCo 3. The manifest has 72 ordinary shared Rust cases plus three separate panic cases, at O0/O2 with explicit overflow checks: 150 configurations and 2,032 base runtime vectors per target. OS-9 adds 26 relocation executions with unchanged child modules and inputs. Ordinary cases have literal expected outputs; the host is an additional oracle. Expected panics require the observed Rust panic path. Test operands arrive after compilation, through debugger transport or a process-owned input file. [Stress coverage](stress-tests.md) describes the stress and combination matrices, native ABI probes, object-mode/PHI checks, the isolated carry mutant, and bounded differential generation.

The first constant milestone also remains independently reproducible with `python3 tools/bringup.py`. Later tests use real core, with the explicit formatting restrictions described in the ABI document. Shared vectors cover calls, byte boundaries, signed extrema, branches, loops, memory, arrays/slices, aggregates, C/assembly ABI probes, function pointers, wider integer operations, enums, generics, dynamic dispatch, and observable drop. This is evidence for those tested cases, not a claim that arbitrary Rust programs or every core API work.

Every attempt saves its source, inputs/expectations, diagnostics, LLVM IR, assembly, linked media, emulator logs, result memory/files, and status. OS-9 also retains child exit status and native location snapshots. Older passing attempts move to `build/history`; older failures move to `build/failures`. A target pass requires a verified result and completion, and checks the relevant return/runtime invariants. Summary files retain actual vector statuses, including expected `PANIC_OR_TRAP` outcomes.

## Remaining blockers

- OS-9 Level 1 now builds restricted core and has an execution adapter. The initial `core::time` allocator failure and subsequent formatter/UTF-8/IPv6 failures were reduced to the shared one-index-register constraint and fixed in LLVM. Historical failures are retained under `build/os9-debug`; none of these core modules was disabled to make the build pass.
- The early isolated OS-9 `no_core` probes remain separately reproducible; their structural validation is excluded from runtime pass totals. The shared suite uses core and a real NitrOS-9 boot.
- The available CoCo 3 profiles exercise Level II process addressing and physical MMU relocation; true NitrOS-9 Level III remains unsupported because a compatible bootable base is missing. General OS services beyond startup, binary file I/O, fork/wait/signal, and padding-module management remain outside the suite's claims.
- Unrestricted core, 128-bit arithmetic/formatting, floating point, allocation, unwinding, interrupts, threads, and std are outside the supported/tested scope. Unsupported instructions/operations fail compilation or linking; the explicitly excluded 128-bit formatting traits panic with a clear unsupported message.
- Setup currently supports Linux x86-64/WSL2. CoCo firmware must be supplied locally. Cartridge startup assumes firmware entry and masks interrupts; standalone reset/interrupt support is not claimed.
