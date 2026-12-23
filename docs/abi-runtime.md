# ABI and runtime

## Compiler integration

The pinned rustc is built against LLVM-MC6809 directly. Its LLVM 24 APIs predate some APIs expected by the pinned Rust revision. The integration patch registers the MC6809 component and uses the fork's existing target-options, legacy emission, and ThinLTO interfaces. `patches/rustc-mc6809.patch` records all changes; `tools/patch_rust.py` reproduces them from the pinned source archive.

The target installs the [same float-enabled core artifact](unified-core.md) in the no_std and std sysroots for a given target. Upstream `alloc` uses the matching size configuration and application-defined allocation-failure handling. Actual f32/f64 parser/formatter execution coverage and ROM/DECB memory limits are recorded separately. Native u128/i128 arithmetic and decimal Display are now available; the MC6809 decimal adapter uses byte limbs and standard Formatter padding to fit cartridge ROM. The earlier `no_i128_fmt` fallback is retained as an optional configuration, but is no longer enabled by the normal build. This remains restricted core/alloc support. The isolated `tests/bringup/constant_no_core.rs` probe is only for testing the compiler/loader independently of core bring-up.

Custom target descriptions use `arch = "mc6809"`. Rust represents this as its explicit extensible architecture variant. This preserves `cfg(target_arch = "mc6809")` without borrowing another CPU's layout or behavior. Rust inline assembly supports the documented [MC6809 register and clobber contract](inline-assembly.md); external assembly probes continue to use LLVM's assembler.

## Layout and calls

The LLVM layout is big-endian, 16-bit ordinary pointers, byte alignment for 8–64-bit integers, and an 8-bit stack alignment. Native i128/u128/f128 retain 16-byte alignment. LLVM's special address space 1 has 8-bit direct-page pointers; ordinary Rust references remain in address space 0. Rust field offsets, niches, and enum layout come from rustc. `repr(Rust)` layout is not assumed to match the host or C.

The initial Rust calling convention passes aggregate arguments and returns indirectly. Scalars retain their LLVM types, with extension attributes for integers narrower than the 16-bit C `int`. LLVM-MC6809 performs physical lowering:

- First byte argument in B; first word/pointer in X when available.
- Remaining arguments on S, big-endian; byte stack arguments occupy one byte.
- Byte return in B; word/pointer return in X; wider returns through caller-owned storage.
- Y and U are callee-saved. A, B, X, condition flags, and compiler direct-page scratch are caller-saved.
- S is the call stack. U may be the frame pointer. DP selects the compiler's scratch page and is fixed while generated code executes.

The checked subset of `extern "C"` must be described by executed Clang/assembly probes, not by the fact that Rust-to-Rust calls happen to work. Mixed arguments, eight stack/register words with an independent placement witness, and aggregate sizes 1,2,3,4,5,7,8,9 (including a nested aggregate) have shared execution probes in `tests/adapters/combinations.{c,S}`. These probes now use the locally built patched Clang and the same LLVM library as rustc. Before that compiler is built, the release Clang frontend can feed patched llc as a bootstrap fallback. Variadics, interrupt functions, and other untested ABI features are not claimed.

The [ABI Cafe cartridge runner](abi-cafe.md) also exercises the generated C ABI
corpus with the upstream release Clang, the locally patched Clang and rustc.

## Disk BASIC

The upstream DECB linker script reserves `$3F00–$3FFF` for direct-page storage and places startup/code from `$4000`. It initializes BSS, calls C `main`, and restores BASIC's entry stack and DP on return. The C adapter calls the separately compiled Rust entry using runtime operands and serializes the result.

The BASIC launcher executes `CLEAR 200,&H3DEF`, reserving the lower canary at `$3DF0–$3DFF` and the test mailbox at `$3E00–$3EFF` as well as the program above it. Allocation cases use their bounded static Rust arena. The supplemental `runtime/decb-bounds.ld` asserts BSS ends at or below $8000; NOLOAD BSS is absent from the DECB envelope and must be bounded separately. Inputs and outputs use explicit big-endian byte encoding:

| Offset | Meaning |
| --- | --- |
| 0–1 | State: `$6809` ready, `$600D` complete, `$DEAD` Rust panic, `$BAD0` native abort |
| 2–3 | Host-provided vector ID |
| 4–9 | Three runtime `u16` inputs |
| 10–11 | Completed vector ID |
| 12–15 | Computed `u32` output |

The adapter initializes sixteen guard bytes at `$3DF0` to `$A5` and at `$3E10` to `$5A`; a normal result requires both to remain intact. The ready function remains reachable until a nonzero vector ID arrives. Debugger attachment waits for a completed single CPU step before inspecting RAM. The constant case deliberately steps beyond the ready entry and revisits it three times before supplying inputs.

The generated program writes completion last. GDB stops at adapter symbols; the runner verifies state and values rather than treating a breakpoint or emulator exit as success. Startup has a 30-second deadline and each continue operation a 10-second deadline. GDB listens only on loopback.

Rust panic aborts through the marked handler. Freestanding C `abort` and `_exit` enter a separate nonreturning `native_trap`; this path cannot satisfy an expected Rust panic. The O0 CRC case permanently checks that retained core abort references resolve. Arithmetic and memory helpers come from the selected runtime and must resolve at link time. The local signed/unsigned 64-bit multiply-high helpers use four bounded 32×32 partial products implemented through existing 64-bit operations. LLVM emits calls to these helpers when it creates multiply-high operations. There are no placeholder arithmetic definitions. Wider/core functionality is accepted only as its execution tests pass.

## Cartridge

The bare-metal target emits a 16 KiB `.rom`, mapped at `$C000`. Firmware transfers control to the cartridge; startup, generated code, and runtime make no BASIC calls afterward. Only `$C000–$FEFF` is used for code/constants/data images because `$FF00–$FFFF` contains CoCo I/O and vectors. The remaining physical ROM bytes are padded to 16 KiB.

`runtime/cartridge.ld` places DP scratch at `$2000–$20FF`, initialized data from `$2100`, and BSS after data. Writable storage must end below `$3500`. A 16-byte guard starts at `$3500`; S starts at `$3D00` and grows downward. The mailbox remains `$3E00`. Linker assertions reject overflow and unsupported initialized direct-page sections. Startup masks IRQ/FIRQ, sets DP to `$20`, clears BSS and scratch, copies initialized data from ROM, initializes the guard, and calls `main`. Returning reaches the explicit `rom_complete` loop. Startup leaves interrupts masked. Applications may explicitly install the tested VSYNC handler in runtime/irq.S, which saves all 24 compiler scratch bytes as well as relying on the hardware IRQ frame; see runtime-library.md. Standalone power-on reset without CoCo firmware entry remains outside scope.

Tests deliberately poison data/BSS before initialization. After return, the runner verifies S=`$3D00`, DP=`$20`, the guard, and exact mapped ROM contents. Linking first creates an ELF with distinct data VMA/LMA; standard objcopy emits the load image. This avoids treating writable RAM addresses as positions in the cartridge file.

## OS-9 process ABI

`mc6809-unknown-os9.json` selects the upstream OS-9 PIC lowering and native OS-9 compiler-rt archive. U is the process data base; DP equals its high byte. An explicitly aligned frame uses Y as the frame pointer, leaving only X available as an index register. The backend handles pointer stores, pointer offsets, and indirect calls without requiring a second index register. Auto-increment fusion is disabled for these frames; immediate pointer arithmetic uses a word-bank pseudo that preserves CC during expansion. Indirect targets are saved before register-argument copies occupy X, then called through stack-indirect addressing. Other targets retain their existing lowering.

The upstream CRT initializes each process's data/BSS and exits through OS-9. The test adapter uses process-owned buffers and binary files, with no absolute result mailbox. A separately assembled snapshot routine records U, DP, S, and the relocated `_start` before and after the Rust call. A normal result requires these snapshots to agree and DP to match the aligned process data page. The assembly preservation probe leaves U fixed on OS-9 and checks its saved value; DECB/cartridge probes also exercise a changed U sentinel.

For native completion profiles, the test adapter builds `finish` with `OS9_EMULATOR_COMPLETE`: after successfully closing `/dd/done`, it reads the reserved emulator strobe `$FF7E`. The configured XRoar CoCo/RS-DOS machines leave that read-only address unassigned. A read trap requests graceful emulator exit after 10 ms of simulated time, saving the virtual disk; it never supplies a passing result by itself. `OS9_COMPLETION_TRAP=0` retains the fixed-time execution path. Level 1 keeps its existing echo completion path. Vector execution shares a bounded pool across cases; every vector still boots a private disk, and relocation replays wait for their normal-layout evidence.

A native supervisor uses F$Fork/F$Wait to record the child exit status independently of its output. On the CoCo 3 profiles, the shell starts a separate native completion program after the supervisor exits; this avoids relying on a legacy standalone echo utility. A normal vector requires exit zero, exactly four matching result bytes, valid location snapshots, and the shell's completion file. A panic vector requires the Rust handler's `PNIC` packet and exit 101; an unrelated nonzero exit cannot satisfy it. Startup/runtime failures, malformed packets, missing completion, and wrong results remain distinct failures.

The test linker reserves a 128-byte static heap and the upstream 2 KiB stack, with a 4 KiB runtime memory request. Most tests avoid allocation; the separate Vec/Box cases use a static 512-byte Rust arena, independently of this small C heap. Selected relocation checks use a larger parent allocation and hold a valid padding module resident while the child runs. They reuse the exact child module and vectors. Level 1 requires different virtual code and process-data addresses, then unlinks the padding module. Level 2 forks a sleeping padding process, requires different physical code/data mappings, and terminates/reaps the padding process with F$Send/F$Wait after the tested child exits.

`build/os9/boot.dsk` is a minimal pinned NitrOS-9 Level 1 disk for the original 6809 CoCo 1/2. Upstream lld produces program modules; upstream `os9-module-check` validates headers and CRC before execution. XRoar boots through Disk BASIC's DOS entry, then the OS kernel provides process and filesystem services. No 6309 code generation, Unix fork semantics, Rust signal handlers/unwinding, or broad C-library compatibility is claimed.

## CoCo 3 and later distributions

The same `mc6809-unknown-os9.json` compiler target is used for later kernels. A CoCo 3 profile selects the original 6809 CPU, 512 KiB RAM, a complete Super Extended BASIC ROM, and the appropriate disk. Rust functions and explicit expectations are unchanged across kernels.

Level II processes have private 16-bit address spaces. U/DP zero is valid and must not be rejected as it is in the Level 1 process-area check. Native location packets have two 15-byte snapshots: the original seven bytes plus eight six-bit MMU bank numbers read from `$FFA8–$FFAF`. Floating upper bits are masked. For virtual address A, the reported physical address is `bank[A >> 13] * 8192 + (A & 8191)`. The entire snapshot must agree before/after Rust returns. Relocation probes compare physical mappings because virtual U and the module entry can legitimately remain identical between processes.

Available profiles cover current pinned NitrOS-9 Level 2, Tandy OS-9 Level II 02.00.01, the archived 03.00.02 beta, and the unreleased Tandy windowing distribution. The beta's floppy startup path and DMK image format are recorded configuration adaptations, not changes to its kernel or Rust computation. `tests/os9_profiles.json` records hardware, process model, media path, and completion transport for each profile.

NitrOS-9 Level III's historical file-manager mapping experiment is distinct from the Tandy archive's “Level 3” windowing label. A compatible Level III kernel has not been booted, so that profile is explicitly UNSUPPORTED.

## 128-bit arithmetic interfaces

Native Rust i128/u128 and f128 values retain the data layout's 16-byte alignment. Compiler-private arithmetic calls use output/input/input pointers to three 16-byte big-endian buffers, with one-byte buffer alignment. Callers allocate temporaries on the stack; register preservation follows the existing pointer C ABI. No C __int128 or C binary128 value ABI is claimed. Native integer helpers are Rust byte-limb code; floating helpers use the pinned portable SoftFloat subset. Both lower to original 6809 operations, including MUL for byte products. See [binary128](f128.md) and [runtime library](runtime-library.md) for supported operations, flags and limits.

The aligned-frame regression establishes that temporary outgoing arguments move S: frame-index elimination applies SPAdj only to S-relative locals. Incoming arguments continue through the stable U/Y frame pointer. The reduced ABI test fails with the saved old backend and passes with the fix.

The allocation-free services API uses a native C bridge in
`runtime/services.c` for DECB console and OS-9 sequential I/O; it does not define
an additional Rust/C ABI. Path lifetimes and native signed 16-bit transfer counts
are handled inside `coco_runtime::{io,fs,time}`. ROM text is direct volatile
screen access. See [services](services.md) for ownership, error behavior and
platform limitations.

Rust lends native transfer buffers for the call only and limits the requested
length to the positive range of the signed 16-bit result. A returned count
above the request is rejected, and errno is consulted only for a negative
result. Each native implementation must respect the supplied length while
accessing the buffer.

The all-RAM Disk BASIC bridge borrows its low-RAM buffer across the entire
copy and firmware call. It masks IRQ/FIRQ before claiming the buffer and
reports `EBUSY` if another call already owns it. It checks firmware stream
counts before copying read data or advancing a write. Sector commands borrow
a complete 256-byte buffer and support RS-DOS read and write. The launcher
restores the original interrupt mask on return to BASIC.

## Firmware hooks and critical sections

The new [interrupt/driver ABI](interrupts-and-drivers.md) keeps startup and the
original memory map. It adds balanced CC save/mask/restore, LLVM compiler
barriers, runtime-DP scratch preservation for VSYNC and CART FIRQ, and public
BASIC-vector calls with DP=0. OS-9 uses SWI2 GetStat device services rather than
raw PIA/vector access. The legacy `runtime/irq.S` ABI remains available.

## ABI stress regression results (2026-12-16)

The existing `abi_register_pressure`, `abi_many_arguments`, `abi_large_frame`
and `abi_stack_balance` cases were rerun at O0/O2 on HDB-DOS, NitrOS-9 Level I
and Level II. All 24 target configurations passed, covering 426 runtime input
vectors. The cases hold mixed-width values live across calls, pass enough mixed
arguments to use stack slots, and access frame offsets around 15/16 and
127/128 plus negative offsets. The O2 object disassembly check confirms the
expected 5-, 8- and 16-bit indexed addressing modes. The stack probe makes up
to 3,071 sequential calls while checking that S, U and each return value are
restored. `abi_many_arguments` uses an
independent native C caller probe; `abi_stack_balance` uses an external 6809
assembly caller/callee probe, so Rust-to-Rust agreement is not the only ABI
oracle.

The exact sources, vectors, O0/O2 statuses, generated assembly and emulator
artifacts are recorded in
[`abi-stress-2026-12-16.json`](../tests/results/abi-stress-2026-12-16.json)
and under `build/btreemap-api-work/abi-*`.
