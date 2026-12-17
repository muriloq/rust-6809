# Software atomics and Arc on HDB-DOS

The optional `coco-runtime` features `atomics` and `arc` provide software
atomics and reference counting on a single 6809 running HDB-DOS/Disk BASIC or
OS-9 with the private-process signal provider described below. `arc` also
enables `alloc` and `atomics`. These opt-in, wider portable-atomic APIs remain
separate from Rust's native atomics and `alloc::sync::Arc` / `std::sync::Arc`.

DECB alone enables native `core::sync::atomic::AtomicU8`, `AtomicU16` and
16-bit pointer atomics. The 6809 has no hardware atomic instructions; LLVM
lowers these operations to `runtime/core_atomics_decb.c`, which masks IRQ/FIRQ
through the existing critical-section assembly. The guarantee is limited to
one CPU and handlers that follow this exclusion protocol. OS-9 keeps native
`core` atomics disabled because its process-private signal provider requires
explicit per-process initialization; use the optional provider only after
installing it. See [the runtime execution evidence](no-std-api-execution.md).

```toml
coco-runtime = { path = "../../crates/coco-runtime", features = ["arc"] }
```

Use `coco_runtime::atomic::{AtomicU16, Ordering}` and
`coco_runtime::sync::{Arc, Weak}`. `collections::Arc` and
`collections::ArcWeak` are aliases; the existing `collections::Weak` remains
Rc's weak pointer.

The vendored upstream implementations are portable-atomic 1.15.0,
portable-atomic-util 0.2.8 and critical-section 1.2.0, under MIT/Apache-2.0.
Original Cargo manifests remain as Cargo.toml.orig; local manifests use only
offline path dependencies and the required features. Archive URLs, SHA-256,
local changes and individual file hashes are in
`crates/coco-runtime/vendor/atomics-sources.json`. The one source adaptation is
`patches/portable-atomic-mc6809.patch`: portable-atomic's fence uses a compiler
fence on the supported single-CPU interrupt-exclusion configuration. The LLVM
backend still rejects unsupported system-scope fences. No native CAS or
floating-point instructions are invented.

## Atomic operations and exclusion

The public module exposes boolean, pointer, signed/unsigned 8/16/32/64-bit and
pointer-sized types, Ordering, fence and compiler_fence. Upstream load/store,
swap, fetch operations and compare_exchange use the critical-section fallback.
Each access saves CC, masks both IRQ/FIRQ with the existing external `.S`
implementation, orders compiler memory accesses, and restores the saved state.
Nested operations preserve the enclosing section. Relaxed operations may be
stronger than requested. `is_lock_free()` reports false for this backend.
NMI, DMA, multiple CPUs, process-shared memory and foreign handlers bypassing
the protocol are outside the contract. Do not mix these atomic accesses with
unsynchronized ordinary accesses to the same bytes.

Operations on wider values keep interrupts masked longer. This is a correctness
implementation, without a universal interrupt-latency guarantee. Existing
firmware ownership and callback contracts still apply.

## Arc and deferred destruction

Ordinary Arc allocation and its last strong/weak release belong in main code.
A last strong release may run arbitrary T::drop; a final weak release may free
the allocation. The current arena forbids allocation/deallocation in interrupt
handlers. Arc reference counts do not turn an arbitrary payload into Sync.

For IRQ/FIRQ ownership, use `DeferredDrops<N>` and `DeferredArc<T,N>`, with
T: Send + Sync + 'static. Each handle reserves one slot before it can enter an
interrupt. `try_clone` returns None when all slots are reserved or queued;
`try_wrap` returns the original Arc on failure. Dropping a handle only publishes
its pre-reserved record, without allocating, decrementing a reference count,
executing T::drop or overflowing a queue.

```rust
use coco_runtime::sync::{Arc, DeferredDrops};
static RELEASES: DeferredDrops<8> = DeferredDrops::new();

// Main code: configure the allocator first.
let handle = RELEASES.try_wrap(Arc::new(42u16)).ok().unwrap();
let irq_handle = handle.try_clone().unwrap();
// Transfer irq_handle through an appropriately protected mailbox.
drop(irq_handle); // Also valid in a registered IRQ/FIRQ callback.
drop(handle);
// Main code only: may execute arbitrary destructors and free allocations.
unsafe { RELEASES.drain(8); }
```

The queue deliberately retains references until drained. Drain is unsafe because
it must run where destructors and allocator access are allowed, outside interrupt
handlers. It releases at most the supplied number of records and performs each
actual Arc drop outside the critical section. Slot reservation also bounds RAM
use. Ordinary Weak handles must still be released in main code. No asynchronous
runtime, threads, standard Mutex or OS process-shared Arc is added.

## OS-9 private-process protection

OS-9 now has a separate provider. It does not mask IRQ/FIRQ, alter kernel
code, install system calls or stop scheduling. Before the first atomic/Arc
operation, main must exclusively install the process-lifetime signal adapter:

```rust
use coco_runtime::os9_signals::Signals;
let mut signals = unsafe { Signals::install()? };
// Atomic and Arc operations can now run.
signals.with_exclusion(|signals| {
    // Group operations here. poll/dispatch report SectionActive.
});
signals.dispatch(8, |number| {
    // Main context: atomics, Arc destruction and ordinary allocation are valid.
    // Apply the application's explicit policy for this signal number.
})?;
```

Installation is unsafe because the application must own F$Icpt exclusively for
the rest of the process, with no foreign asynchronous Rust intercept, other
Rust threads or user-space scheduler switches inside a section. Objects must
remain private to this process. Kernel preemption is allowed: other processes
have different data areas and do not execute callbacks on these objects.
Dropping Signals does not unregister the intercept or reset the provider;
keep dispatching, or deliberately accept deferred signals. Installation is
one-time; a second attempt returns AlreadyInstalled.

F$Icpt points to an original 6809 assembly stub. The kernel supplies B=signal
and U=the private flags array. The stub writes one flag byte and RTIs through
the kernel's saved frame. It touches no compiler DP temporaries, invokes no
Rust callbacks and allocates nothing. Nested delivery of the same number
coalesces safely. Signals 2..255 are stored in a 256-byte table. Kill 0 and
wakeup 1 retain kernel semantics; installing an intercept replaces the normal
termination policy for signals 2..127, so the application must handle them
explicitly when dispatched. This is not immediate/asynchronous Rust signal
handling, a counted event queue or FIFO delivery.

The provider saves/restores a process-local nesting flag and applies compiler
fences. poll consumes flags in round-robin order and refuses to consume any
while a section is active. dispatch runs at most its budget of callbacks in
the caller's main context. A flag is cleared only if the byte read was nonzero:
a signal arriving just after an empty read must remain pending. Repeated
occurrences before consumption coalesce; a subsequent occurrence remains
observable after consumption. F$Send errors, including the kernel's existing
pending-signal errors, propagate to the caller.

Using an atomic operation before installation reaches the Rust panic handler
(exit 101 in the tests), rather than performing an unprotected operation.
`sync::Arc` still differs from `alloc::sync::Arc`/`std::sync::Arc`; native core
atomic availability is unchanged. There is no interprocess shared-memory Arc.
Ordinary Arc destruction in a dispatched callback is allowed because the
callback runs in main context; HDB-DOS IRQ callbacks still require the deferred
release mechanism described above.

The independent sender test forks the same module with a C-only child entry.
The child verifies its provider is uninitialized in its own data area, sends
four real kernel signals, and exits 37 while its parent retains a section and
waits. An assembly witness checks D/X/Y/U/S, DP and all 24 compiler scratch
bytes across real signal delivery. The same module is also replayed at a
different load/data location. These tests demonstrate continued scheduling,
private per-process state, register preservation and deferred callback delivery.

The Arc test exposed an SDK-script edge case: empty constructor table bounds
fell outside all mapped data regions when BSS required 16-byte alignment. Native
OS-9 links now reuse the existing std script corrections, plus a two-byte
minimum data image so empty bounds map to actual process data. Constructors'
start/end remain equal; no initializer is invented. This preserves the SDK CRT,
OS-9 module format, disk pipeline and loader. Explicit linker scripts are
preserved. The Arc case checks the real heap address alignment as well.

## Reproduce

For the OS-9 increment alone, after rebuilding the OS-9 sysroot/native archive
with `python3 tools/build.py --core-only --target os9`:

```sh
python3 tools/test_os9_atomics.py --output build/os9-atomics-check --jobs 4
```

This checks NitrOS-9 I/II at O0/O2, initialization failure, an independent
sender/CPU witness and relocation, Arc release from dispatched callbacks,
coalescing and bounded dispatch. A deliberate bypass of the gate must return
WRONG_RESULT=5 on both vectors at O0/O2. The Cargo example is built and actually
executed on OS-9, with exit status, console bytes and completion verified.


With the pinned compiler, target sysroots, XRoar and local firmware installed:

```sh
python3 tools/test_atomics.py --output build/atomics-check --jobs 2
```

Use a fresh output directory. Tests force the critical-section fallback on the
host, run contended RMW from eight threads, and run the same case bodies with
runtime vectors on 64 KiB DECB/HDB-DOS at O0/O2. Compact LTO preserves O0 test
bodies while optimizing dependencies for size. Cases cover boundary carries,
CAS success/failure, signed arithmetic, pointer/bool operations, 64-bit values,
all four IRQ/FIRQ mask combinations, nested exclusion, real VSYNC contention,
Arc/Weak lifetime and repeated heap reuse, bounded queue exhaustion and an Arc
released by a real IRQ with destruction deferred to main.

A deliberately corrupted saved FIRQ mask must produce WRONG_RESULT=2 on both
vectors at O0/O2. The normal provider must pass those same vectors. HDB-DOS
has no qualified external CART FIRQ edge source in this test setup: mask restore
is tested, but actual FIRQ callback execution is not newly claimed. Physical
CoCo/mini IDE qualification remains pending.

The gate also builds and executes the actual Cargo example in
`examples/atomics`, checks its success message after computed assertions and
return to BASIC, runs the OS-9 private-process signal/Arc gate, and runs existing default
no_std services on HDB-DOS and NitrOS-9 Level II. Sources, .s/.ll, linker maps,
private disk/IDE images, expected/actual vectors, failure logs and source hashes
are retained under the output directory.

The [qualification record](../tests/results/atomics-arc-2026-12-15.json) contains
104 verified feature executions (32 configurations), 23 host tests with the
critical-section fallback forced, 80,000 contended host increments, the actual
Cargo product check and deliberate restore corruption detection. The latest
full pipeline unit run passes 217 tests. Raw evidence is in
`build/atomics-qualified`; this is emulator qualification, not physical hardware.

The [OS-9 qualification record](../tests/results/os9-atomics-2026-12-15.json)
records 36 configurations and 120 verified NitrOS-9 I/II executions, including
8 expected initialization panics and relocation replays. The real Cargo OS-9
product and the negative gate-bypass control pass. All 221 pipeline unit tests,
23 forced-fallback host tests and 80,000 contended host increments pass. A fresh
HDB-DOS regression verifies 52 additional feature vectors. Raw evidence is in
`build/os9-atomics-qualified` and `build/os9-atomics-hdbdos-regression`.
