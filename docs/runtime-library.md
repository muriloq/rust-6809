# Bounded runtime library and hardware

The active HDB-DOS / NitrOS-9 I/II service unification and qualification command
are documented in [shared services](shared-services.md).

`crates/coco-runtime` is no_std; its optional HashMap feature uses a pinned,
vendored hashbrown with no transitive dependencies. It supplements
restricted upstream core; it does not replace Rust's frontend or core.

* `wide::Wide([u8;16])`: unsigned 128-bit add/subtract with carry/borrow,
  comparison, wrapping multiply, quotient/remainder (None on zero), and decimal
  output through `core::fmt::Write`. All bytes are big endian on every platform.
  This byte API also supplies the compiler-private helpers for native Rust
  u128/i128 multiplication, division/remainder, high products and shifts. Native
  add/subtract, comparisons and bitwise operations split into ordinary bytes/words.
  Tested cases cover all result words, signed extrema, cast/sign extension,
  carry/borrow flags, valid shift boundaries, rotations, constant division and
  values held across multiple helper calls. Unlisted integer intrinsics remain
  outside the verified coverage. Five host unit tests include 4,096 deterministic native
  u128 comparisons, a boundary matrix, decimal maximum, and arena reclamation.
* `arena::Arena`: contiguous fixed-block allocation with alignment checks,
  exhaustion, deallocation and reuse. Keep the arena fixed while pointers live;
  callers must uphold raw-pointer and deallocation contracts. Metadata uses
  bounded 16-bit runs. Requests that do not fit available aligned slot starts
  return None. No general-purpose allocator or fragmentation guarantee is claimed.
* `arena::GlobalArena`: `GlobalAlloc` adapter for a static, single-threaded heap.
  Its unsafe constructor requires serialized allocation and forbids allocation
  in IRQ/signal handlers. It never masks interrupts for arbitrary Rust code.

`build.py` now builds full upstream alloc, including infallible allocation paths.
Enable the runtime's `alloc` feature for real Vec/String/Box/Rc/BTreeMap, or
`hashmap` for the pinned hash table. Configure a heap and reporting handlers
with `application_runtime!(bytes,slots)`; use fallible APIs for recoverable OOM.
The previous no_global_oom_handling build is historical, not the current default.
See [services](services.md) for supported configurations and memory limits.
Separate Vec/Box execution cases test allocation, every initialized
value, drop and repeated reuse on a 512-byte heap; the Vec case additionally
rejects a 4,096-byte request. A 33rd small allocation explicitly verifies Vec reclamation: exactly 32 leaked 16-byte allocations would merely fill the heap. Replacing only the isolated deallocation routine with RTS produces WRONG_RESULT with the dedicated reclamation-error value on all four vectors at O0/O2 (`build/allocator-mutation/summary.json`). Expected sums and input vectors are unchanged. Combined unoptimized tests exceeded the 16 KiB ROM
window, so executable cases are separate; the memory limit was preserved.

A DECB O0 Vec regression exposed a missing link bound: NOLOAD BSS placed the
heap at `$7F30–$816F`, crossing into BASIC ROM. The file envelope alone could not
detect this. Bounded allocator scans/clears now use simple loops, reducing O0
code enough that the corrected Vec build, including its reclamation probe, has a BSS end of `$7D40` for the same 576-byte arena. Inputs, heap size,
allocation count and expected outputs are unchanged. `runtime/decb-bounds.ld`
adds only an assertion to the existing linker script; it rejects BSS beyond
`$8000` with a clear diagnostic. `tests/compiler/decb-bss.S` permanently checks
that rejection. The original four WRONG_RESULT vectors and corrected library
reruns remain separate evidence.

The arena permits allocation/deallocation inlining on OS-9 again. The
[aligned-frame backend fix](os9-aligned-frames.md) moves a folded pointer
comparison's value into the word register bank while keeping its address in X.
This removes the reproduced register-allocation failure without reducing frame
alignment. The DECB call policy and GlobalAlloc adapter call boundaries remain
unchanged. The original failing IR is retained under
`build/arena-regressions/os9/library_arena/O2`.

## Firmware-compatible drivers and interrupt exclusion

The [critical-section and firmware driver API](interrupts-and-drivers.md) adds
nested IRQ/FIRQ masking, lifetime-scoped mutex access, BASIC console/keyboard/
joysticks/DAC, firmware-chained VSYNC and a full-state CART FIRQ wrapper. OS-9
uses kernel SS.Ready/SS.Joy through native paths. Its dedicated execution gate
includes independent register/DP/stack probes, external device inputs and
mutation controls. The older raw hardware API below keeps its own contract;
its limitations do not describe the newer firmware API.

## ROM hardware ownership

The `hardware` module is excluded from OS-9. Construct its Hardware token only
with exclusive ownership of both PIAs and text memory, including IRQ users.
`text_at` bounds checks 32×16 text RAM; ASCII bytes map to six-bit screen codes.
`keyboard_matrix` configures the PIA DDRs and returns eight columns of seven
active-high row bits. It is a raw snapshot, without ASCII decoding, ghosting
removal or debounce. Tests verify the released-key matrix; key-down injection
and physical keyboard behavior are not yet validated.

`enable_dac` selects the DAC mux, sets its six output bits, and routes sound.
`dac` accepts 0..63 and preserves the lower serial/cassette bits; invalid samples
are rejected. `disable_dac` gates sound off. Tests check register output samples
and display bytes against emulated hardware; an audible waveform or frequency
accuracy is not inferred from those checks.

`start_vsync`/`stop_vsync` link `runtime/irq.S` (`cargo_coco.py --irq`) and require
an application `extern "C" fn coco_irq_callback()`. The handler acknowledges
PIA0 VSYNC and saves/restores all 24 compiler direct-page scratch bytes, using
native 16-bit loads and PSHS/PULS. IRQ hardware saves the CPU registers; RTI
restores that frame. The API assumes ROM DP=$20 and initially masked IRQ/FIRQ,
installs the RAM IRQ vector at $010C, and leaves FIRQ masked. Stop restores the
vector and PIA control registers and returns with interrupts masked. Tick rate
follows the emulated video standard (NTSC/PAL), not a universal millisecond unit.
No arbitrary nesting, FIRQ, reset-vector, OS-9 IRQ ownership or allocator use
inside callbacks is claimed.

The real VSYNC test performs runtime Rust calculations while callbacks clobber
compiler temporaries. A deliberately broken restore produces WRONG_RESULT at
O0/O2. The optimized word-stack handler saves 556 cycles against a byte-copy
reference: O0 7,653→7,097; O2 2,490→1,934. Three repeats match exactly at fixed
SAM slow speed; intervals include the callback and RTI, excluding hardware
interrupt entry. The refreshed record is `build/irq-benchmark-verified/summary.json`. This is one callback workload, not universal interrupt latency.

## OS-9 process services

`os9` is enabled only for target_os=os9. Link `runtime/os9_api.S` for process ID,
nonzero tick sleep, and six-byte calendar time. Zero sleep is rejected to avoid
an indefinite wait; interrupted sleep returns the remaining ticks. The wrappers
preserve U/Y and use original 6809 SWI2 calls, not direct PIA/GIME access. Existing
platform adapters continue to exercise file I/O, fork/wait/signal and relocation.
The new service tests run on CoCo 3 NitrOS-9 and Tandy Level II. General POSIX,
threads, unwinding and true NitrOS-9 Level III remain outside the verified scope.

```sh
RUSTC="$PWD/.tools/bootstrap/bin/rustc" RUSTDOC="$PWD/.tools/bootstrap/bin/rustdoc" CARGO_TARGET_DIR="$PWD/build/runtime-host" .tools/bootstrap/bin/cargo test --offline --manifest-path crates/coco-runtime/Cargo.toml
python3 tools/smoke.py --group library
python3 tools/smoke.py --group allocation
python3 tools/smoke.py --target rom --manifest tests/runtime_cases.json --group runtime --reuse-rom
python3 tools/smoke.py --target os9 --os9-profile nitros9-l2 --manifest tests/os9_runtime_cases.json --group runtime
python3 tools/benchmark_irq.py --output build/irq-new-measurement
```

Native `write!` now supports tested u32 hexadecimal/decimal and u128/i128 decimal Display, including signed minimum and unsigned maximum. The platform decimal implementation divides a 16-byte magnitude by ten using u16 temporaries and delegates sign/padding to the real core Formatter. It avoids linking the substantially larger general 128-bit divider just to print a number. All 40 output bytes are transported independently; expected strings come from literal vectors. The [unified core](unified-core.md) now enables real f32/f64 parsing and formatting in no_std. Their executable qualification matrix is separate from these integer-formatting cases; complete floating formatting does not fit the original 16 KiB cartridge window.
