# Critical sections, interrupts and firmware drivers

The original interrupt handlers and 6809 implementation live in external `.S`
files. Rust inline `asm!` supports the [base MC6809 register and clobber
contract](inline-assembly.md), including named operands and ABI clobbers.
The external handler/driver boundary remains in place. ROM and Disk BASIC expose `critical`, `basic` and
`interrupts` in `coco_runtime`. OS-9 exposes kernel-backed services instead;
its process API never masks IRQ/FIRQ or installs PIA/vector hooks.

After the pinned compiler/sysroots and OS-9 profiles have been built using the
README instructions, run the complete dedicated gate with one command:

```sh
python3 tools/test_interrupts.py --output build/firmware-check
```

Use a fresh output directory. The gate builds a private input-enabled XRoar in
`.tools/xroar-input`, checks compiler fences and rejected unsafe type uses,
executes O0/O2 ROM, Disk BASIC `.dsk`, NitrOS-9 Level I and all four configured
CoCo 3 Level II profiles, replays the legacy IRQ case and checks two deliberate
mutations. It retains commands, logs, sources, assembly, result blocks and
explicit expected/actual vectors. `execution.json` counts verified executions;
`summary.json` records stage failures. No physical machine is accessed.

## Critical sections

```rust
use core::cell::Cell;
use coco_runtime::critical::{self, Mutex};
static TICKS: Mutex<Cell<u16>> = Mutex::new(Cell::new(0));

fn increment() {
    critical::with(|cs| {
        let ticks = TICKS.borrow(cs);
        ticks.set(ticks.get().wrapping_add(1));
    });
}
```

`with` saves CC, masks IRQ and FIRQ (`ORCC #$50`), supports nesting and restores
the previous CC on normal return. A private nesting count prevents a hook from
enabling an interrupt inside a critical section. Tokens and borrowed values
cannot escape the closure; tokens/guards are not Send or Sync. `Mutex<T>`
requires T: Send to be Sync and only supplies a shared borrow; use Cell/RefCell
for interior mutability. It is single-CPU exclusion, not NMI protection, OS-9
synchronization or a hardware atomic ABI. NMI/foreign handlers must not access
this protected state or compiler temporaries without their own correct glue.
Abort-on-panic never returns; no unwinding guarantee is provided.

A compiler fix legalizes single-thread fences and selects LLVM's `MEMBARRIER`.
The barrier survives instruction selection and constrains memory scheduling;
it needs no 6809 instruction. System-scope fences produce an explicit diagnostic.
Regression checks cover all four LLVM fence orderings at O0/O2, machine verifier
checks, object generation, and rejection of system fences. Compile-fail tests
reject escaped tokens/borrows, Send tokens/guards and simultaneous audio/mux
access. Execution tests check all four original I/F mask combinations and
nested save/restore, including a stack-local mutex.

## BASIC ownership and interrupt ABI

`unsafe { basic::Firmware::claim() }` requires initialized, mapped CoCo 1/2
BASIC ROM/RAM and exclusive ownership of the console, keyboard, analog mux and
PIAs. It checks public service pointers, RAM vector opcodes and text cursor
range. The cartridge CRT retains BASIC low RAM and enters with S=$3D00,
DP=$20 and both interrupts masked. This API depends on the BASIC boot/firmware;
it is not a power-on implementation that replaces the motherboard ROM.

Public service pointers are POLCAT at $A000, CHROUT at $A002 and JOYIN at $A00A.
Their definitions and the firmware interrupt flow are documented in
[Color BASIC Unravelled](https://colorcomputerarchive.com/repo/Documents/Books/Unravelled%20Series/color-basic-unravelled.pdf)
and the [annotated disassembly](https://github.com/tomctomc/coco_roms/blob/master/bas.asm).
Only independently written wrappers and numerical interface addresses are
included here; ROM images and disassembled firmware bodies are not distributed.

| Interface | Contract |
|---|---|
| `Firmware::vsync(callback)` | Own PIA0 CB1/VSYNC; chain the original firmware IRQ handler with DP=0, leaving its flag pending so BASIC still performs its work and acknowledges VSYNC |
| `Firmware::cartridge_firq(callback)` | Own PIA1 CB1/CART; acknowledge via $FF22 and replace BASIC's cartridge-restart action while installed |
| Hook guard Drop | Mask both interrupts while restoring vector and owned PIA enable bit; normally restore the previously selected CPU mask bit |
| Existing `hardware::start_vsync` | Legacy ROM-only DP=$20 API remains separate, with its original initially/finally masked contract; do not combine both owners |

The RAM JMP vectors are $010C (IRQ) and $010F (FIRQ). Existing vectors must
point into firmware ROM: $8000–$BFFF on the cartridge profile, up to $DFFF on
Disk BASIC, whose IRQ handler resides in its disk ROM. Foreign RAM vectors and
unowned enabled PIA interrupt sources are rejected, rather than silently
replaced. Installing a second owner or installing inside `critical::with`
returns Busy. IRQ and FIRQ callbacks do not nest; both CPU masks remain set
through callback execution. Dropping a guard *inside* a critical section keeps
both masks set until its outer closure returns; that closure then restores its
own entry CC. This enclosing-scope rule takes precedence over the guard's old
mask bit. Do not use it as an implicit request to change the outer saved CC.

Callbacks have `unsafe extern "C" fn()` type and take no arguments/results.
They must be bounded, avoid allocation, firmware/OS calls and unwinding, and
serialize shared Rust state through the critical-section protocol. Installation
is unsafe: finish callbacks/guards before returning to BASIC or changing the
ROM mapping, and do not modify vectors/PIA source configuration behind a guard.
CART needs actual external edges; the emulator cartridge supplies these,
whereas its RSDOS cartridge does not. CART FIRQ execution is therefore qualified
on `.rom`, not on a disk-only machine without a CART signal source.

Both wrappers preserve all 24 compiler DP temporary bytes ($00–$17 relative to
the captured runtime DP), independently of Rust's usual callee-save convention.
IRQ relies on the hardware's 12-byte full CPU frame. FIRQ's hardware frame is
only CC+PC (3 bytes), so the wrapper additionally saves D, DP, X, Y and U (9
bytes) before entering Rust. Both use another 24 bytes for temporaries and two
for the callback JSR, plus the callback's own stack. RTI restores interrupted
CC/PC; callbacks must not alter S. Stack usage remains bounded by the existing
CoCo memory layout; arbitrary callback sizes are not qualified.

The independent assembly callback deliberately changes A/B/X/Y/U/DP and every
compiler temporary. Its caller checks each temporary, live register values and
S after real VSYNC and CART interrupts. Additional runtime-input Rust arithmetic
runs across VSYNC callbacks, verifies delayed callbacks while masked and checks
vector/enable/mask restoration. Replacing one restored DP word in a private
handler copy must yield the designated WRONG_RESULT at O0/O2.

## Drivers

| ROM / Disk BASIC API | Behavior and limits |
|---|---|
| `Firmware::write`, `clear`, `cursor` | CHROUT with DEVNUM=0 restored afterward; LF becomes CR. Clear/cursor operate on the BASIC 32×16 text screen at $0400 and its cursor at $0088. Bounds are checked |
| `poll_key` | Nonblocking POLCAT, returning None or a BASIC character. Firmware debounce/key history is retained; this is not a raw matrix snapshot |
| `joysticks` | JOYIN six-bit right X/Y and left X/Y, plus active-high right/left button bits. Restores analog mux/audio controls and DAC output afterward |
| `audio` / `Audio::sample` | Exclusive borrowed analog mux/DAC guard; samples 0..63, rejects 64+, preserves serial/cassette low bits, restores DAC DDR/output and owned control state on Drop |

Firmware wrappers preserve Y/U/DP and masks, enter BASIC with DP=0, and mask
both interrupts during service execution. These calls may delay interrupt
service and are forbidden inside callbacks. Audio excludes firmware joystick/
keyboard operations through the same token while borrowed. Audio restores only
its mux-control bits, and interrupt guards restore only their enable bits, so
one owner does not accidentally re-enable another source.

Tests check BASIC screen bytes (A=$41, 0=$70, space=$60, Z=$5A), cursor/newline,
released and pressed keys, four independent joystick axes including endpoints,
both buttons, DAC samples/invalid values, and restored register state. The
private XRoar adapter supplies external keyboard-matrix/analog/button states
through monitor commands; it never writes guest code, RAM results or event
clocks. A guest `.S` synchronization point lets BASIC observe released keys
before each injected press, preserving its real key-history semantics. A second
mutation changes an external axis without changing expectations and must fail.
DAC register tests establish output bits, not audible fidelity or sample timing.

## OS-9 and mini IDE

`os9::input_ready(path)` uses I$GetStt/SS.Ready; NotRdy maps to false, carry-clear
to true, and other OS errors remain errors. The carry-bit rule also supports
older drivers which leave B=0 on success. RBF can merely acknowledge this call
without checking readiness/EOF: use file Read for file contents, not this query
as an EOF test. `os9::joystick(path, side)` uses SS.Joy and returns the driver's
button/coordinate values; unsupported services remain errors. Console offers
both queries on its inherited path or owned file, allowing an explicit `/term`
console when standard input is redirected. Existing console Read/Write and
`sleep_ticks` remain the I/O and scheduling services; no user-space IRQ masking
or kernel driver registration is attempted.

The tests open `/term`, require a successful joystick query for both sides on
each configured profile (including the current NitrOS-9 Level I console), check
idle console readiness, exact Bad Path Number errors and RBF acknowledgement.
These query checks alone do not qualify OS-9 key-down events; the combined
regression section below adds those sequences. Third-party console drivers are
not generally qualified. The dedicated BASIC input tests do cover key-down and exact
analog positions. True NitrOS-9 Level III, NMI glue, arbitrary interrupt sources
and standalone GIME/device drivers remain outside this increment.

As requested, mini IDE access continues through existing HDB-DOS or OS-9 file
services. No ATA port map is assumed and no direct ATA driver is added. ROM
filesystem calls still return Unsupported: this cartridge layout does not
magically make an HDB-DOS cartridge coexist in the same address window. Physical
CoCo 1/2 + mini IDE validation remains pending.

## Application and retained results

`examples/firmware` is an allocation-free Cargo application using the protected
tick counter, BASIC console, VSYNC guard, joystick and borrowed DAC. It returns
42 only after a real callback and successful driver operations. Build it with:

```sh
python3 tools/cargo_coco.py --manifest-path examples/firmware/Cargo.toml --target rom --release --output build/firmware-app
python3 tools/cargo_coco.py --manifest-path examples/firmware/Cargo.toml --target decb --output build/firmware-disk
python3 tools/test_firmware_example.py --output build/firmware-example-check
```

The example check separately executes both Cargo profiles on ROM and `.dsk`,
verifies its result, screen text and restored S. A cartridge may finish before
the debugger attaches, so it observes the real CRT completion point rather than
waiting forever for an already-passed function entry.

The 2026-12-14 dedicated run verified **30 O0/O2 configurations / 108 vectors**:
10 ROM configurations (42 vectors), 8 Disk BASIC configurations (30 vectors),
10 OS-9 configurations across five profiles (30 vectors), and 2 unchanged legacy
IRQ configurations (6 vectors). There were also four expected-failure mutation
configurations and six type-contract checks. The four Cargo example executions
are additional integration evidence. See the retained machine-readable report
in `tests/results/interrupts-drivers-2026-12-14.json`; the fresh local evidence is
under `build/firmware-validation-final` and `build/firmware-cargo-fixed`.

The initial combined BASIC O0 test exceeded the unchanged cartridge code/data
window by 48 bytes after rebuilding the common core. Replacing panic-formatting
`unwrap` calls with explicit diagnostic results kept every assertion and input
vector while making the test fit. Its failed image/map and the subsequent pass
are retained separately. Earlier diagnostics also retained the initial Disk
BASIC vector rejection and keyboard-history synchronization failure. No failed
run was overwritten or counted as a pass.

The std native archive also contains `os9_api.S`; applications using the
sysroot's `coco_runtime` therefore link these services without manually adding
an assembler file. All selected native sources enter the build fingerprint.
A separate ordinary-main/std-input case verifies this packaging at O0/O2 on
all four CoCo 3 profiles, with required symbols checked in the linked module:

```sh
python3 tools/test_std_os9.py --manifest tests/std/os9_devices.json --profile nitros9-l2 tandy-l2 tandy-l2-beta tandy-windowing --output build/std-devices
python3 tools/report_std_os9.py build/std-devices --output build/std-devices-report.json
```

Its eight positive configurations and four intentional console-output mutation
controls passed. The general smoke gate passed 19 stages, including the 556
unified-core vectors and existing HDB-DOS/OS-9 std cases; after the final native
archive integration, both std sysroots were rebuilt, the eight device
configurations were audited, and the quick gate passed again.

## Combined regression gate and OS-9 keyboard input

`tools/ci.py smoke` and `tools/ci.py full` now require the complete
`firmware-drivers` stage after their existing build/execution checks. A failure
in that stage makes CI fail. `quick` remains the host/unit gate. The same suite
can be run directly after building the core/std sysroots and boot profiles:

```sh
python3 tools/ci.py smoke --output build/ci-drivers --jobs 4
python3 tools/test_interrupts.py --output build/drivers-only --jobs 4
```

The driver gate includes external BASIC inputs, Cargo debug/release applications,
ordinary std device programs and their audits, combined interrupt cases, OS-9
keyboard sequences and deliberate mutations. Its result audit enumerates the
required case/profile/optimization matrix explicitly; missing result files or
vectors fail the gate. Numeric outputs must equal the literal expectations,
with host PASS and verified completion. A keyboard case additionally needs all
seven observed protocol phases; matching output alone is insufficient.

| Stable case ID | Runtime vectors and coverage |
|---|---|
| `runtime_irq_firq_lifecycle` | `(0,65535,0)`, `(42330,23205,1)`, `(65535,1,65535)`; 2/3/5 repeated dual-hook lifetimes, alternating ownership order; both callbacks actually run; independent assembly checks every CPU register, DP temporary and S; nested sections keep both counters fixed while both PIA pending flags become set; canaries surround a 64-byte runtime-dependent buffer |
| `runtime_irq_driver_interleave` | Same vectors; 4/5/7 rounds of VSYNC, firmware joystick, DAC and nested exclusion on ROM and Disk BASIC; dropping the hook while Audio still owns the mux must leave its interrupt-enable bit clear; enclosing mask state, PIA controls, stack and a 32-byte buffer plus canaries are checked |
| `runtime_irq_hook_churn` | Same vectors; 256/257/511 install/remove pairs per optimization, alternating destruction order and keeping four nonlinear mixed values live; checks vectors, mask bits and S after every cycle. Both optimization levels total 2,048 dual-hook lifetimes. Actual delivery from both sources is independently required by the lifecycle case |
| `runtime_os9_console_input` | Logical character triples `A/Z/0`, `M/B/9`, `Q/W/2`; each phase waits for SS.Ready, releases the physical key before consuming the queued byte, verifies the exact byte and returns to not-ready. A separate redirected stream must retain `52 00 FF 0D`, reach Read EOF, and retain RBF's acknowledgement semantics |
| `os9_console_input_std` | The same Rust exercise body, through an ordinary std main/stdin adapter, with the `A/Z/0` vector and identical binary tail |

The explicit arithmetic expectations live in `tests/interrupt_stress.json`
and `tests/os9_input_cases.json`; the main source bodies are identical on host
and target. Inputs arrive at runtime through the existing transport. The CoCo
adapters only perform hardware/OS setup and assertions. The ordinary std case
imports the same keyboard exercise through its declared Rust-module adapter.
The combined no_std cases compile both the Rust body and runtime library at
O0/O2. Ordinary std keeps its existing compact dependency policy while
preserving application O0 bodies. Canary/data checks use volatile loads so
optimized builds still read the actual guard bytes. No ROM/RAM limits were enlarged.

### Keyboard protocol and retained evidence

OS-9 input uses the existing debugger-observer execution path. Test-only
`tests/adapters/os9_input.S` emits a phase through the same diagnostic port used
by the resource profiler. This is not a production driver: actual readiness,
reading, file operations and scheduling all use the existing kernel-backed
runtime. The observer changes only external keyboard state. It does not write
process RAM, instructions, registers or results, and does not alter event clocks.

Phases 1/3/5 press a key; phases 2/4/6 release it after the guest has verified
readiness; phase 7 marks completion. The guest waits eight kernel ticks after
each release, checks the queued byte survives, consumes it, and requires
not-ready afterward. Waiting accepts F$Sleep's documented unslept-tick return,
with bounded retries. Each continue has the debugger timeout, and each stage
has an outer watchdog. The trace records the phases, pressed/released state,
actual Unicode chord, matrix masks, CPU/MMU state and emulator hash.

CoCo 1/2 OS-9 and CoCo 3 VTIO use different alphabetic Shift conventions for
the emulator's BASIC Unicode chords. The external adapter selects the physical
chord appropriate to the profile; the Rust inputs and expected ASCII bytes stay
unchanged. This qualifies the listed characters and default pinned console
configurations, not every keyboard layout or third-party driver.

Two adapter errors found during bring-up have permanent regressions:

* Releasing every Unicode mapping can leave Shift held. `input reset` now
  releases the actual matrix and modifiers together. Its masks must match
  XRoar's unsigned `~0u` initialization: low-byte-only `255` masks produced
  valid-looking low matrix bytes while preventing CoCo 3 keyboard delivery.
* The ordinary std harness normally adapts OS-9 text CR lines to host LF.
  Binary vectors now explicitly declare `binary_stdin: true`, preserving all
  bytes, including CR/NUL/FF, on both paths. A unit test checks all 256 byte
  values, and the execution case checks the exact four-byte tail.

`keyboard-observer.json` retains progress even on protocol failure. An early
phase 7 permits collection of the guest's real failure output and marks the
protocol incomplete; it cannot turn into PASS. The wrong-key mutation presses B
while keeping Rust input/expectation A and must produce `WRONG_RESULT` with
`BA740042` at both O0 and O2. Existing DP-restore, joystick-axis and std-output
mutation controls remain mandatory. None of these mutations modify the installed
compiler, production runtime, normal XRoar installation or expected vectors.

### Combined gate results, 2026-12-14

The complete updated smoke CI passed **20 stages**, including the new mandatory
15-stage driver gate. That gate verified **48 no_std configurations / 162
runtime vectors**, **16 ordinary std configurations**, **4 Cargo applications**,
and all expected mutation controls. The fresh quick gate and the driver gate's
unit run both passed **198 Python tests**, alongside the existing 16 runtime
host tests. The compiler/backend checks and the 556-vector unified-core matrix
also passed in this CI run.

All five OS-9 profiles passed the exact keyboard byte sequence, queued-byte
survival after release, ready/not-ready transitions and redirected binary/EOF
checks at O0/O2. CoCo 3 std passed the same exercise body at both levels on all
four configured profiles. The optimized IR audit confirmed the four volatile
canary loads in each combined buffer test on ROM and Disk BASIC. The unoptimized
ROM text remained within the original cartridge window: the lifecycle,
driver-interleave and hook-churn cases use 12,848, 15,079 and 7,515 text bytes,
respectively; linker bounds and result guards remain enabled.

Retained results and explicit vectors are in
[`tests/results/combined-drivers-2026-12-14.json`](../tests/results/combined-drivers-2026-12-14.json).
Full local logs, source snapshots, generated `.s`, images and observer traces
are under `build/combined-drivers-ci/firmware-drivers`. For example, the generated
lifecycle assembly is
`build/combined-drivers-ci/firmware-drivers/combined-rom/rom/runtime_irq_firq_lifecycle/O2/regression.s`.
The report audit checked all 48 source hashes and native dependencies against
the current checkout. Physical CoCo/mini IDE validation is still the separate
next step; it was not executed here.
