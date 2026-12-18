[Português](../pt-BR/runtime.md) · [English](../en/runtime.md)

# coco-runtime

Runtime does not depend on graphics, video or console. Applications can read files, write text and use system services without compiling renderers. The crate still depends on `libm`; this does not mean every math routine is linked into an application.

## Modules and contracts

| Module | Operations and limits |
|---|---|
| `io` | `Read`, `Write`, `read_exact`, `write_all`, `Console`, `stdin`, `stdout`, `stderr` and formatting |
| `fs` | `File`, `OpenOptions`, directories, bounded reads/writes, removal and platform-specific metadata |
| `basic` | `Firmware` token, BASIC output/cursor, keyboard, joystick, audio and firmware math; outside OS-9 |
| `hardware`, `critical`, `interrupts` | Direct hardware ownership/access, critical sections and interrupts; outside OS-9 |
| `device` | SCF sessions, options, GetStat/SetStat and OS-9 mapping tracking; no graphics types |
| `os9`, `env`, `time` | PID, clock, sleep, environment, joystick and input readiness where supported |
| `process` | Exit, panic and out-of-memory handling; no unwinding |
| `arena`, `collections` | Explicit-capacity heap and optional collections |
| `wide`, `fp09`, `os9::basic09` | Wide integers, floating point and REAL representations |
| `atomic`, `sync`, `os9_signals` | Optional features with platform restrictions |

The [API reference](api.md) includes signatures, arguments, return types and source contracts, including conditional APIs. The [existing services guide](../services.md) details the filesystem and allocator.

## Input and output

`read` can return fewer bytes than requested; zero denotes EOF. `read_exact` returns `UnexpectedEof` on insufficient input. `write_all` repeats partial writes and returns `WriteZero` on no progress. Callers own buffers and basic operations do not allocate.

File writes are binary. Text output translates LF to CR where required by firmware/OS-9. On OS-9 inherited paths 0/1/2 retain redirection; on BASIC stderr shares the screen. `io::Console` is simple I/O, distinct from `coco_console::Terminal`.

Errors include `Closed`, `Unsupported`, `InvalidInput`, `UnexpectedEof`, `WriteZero`, `OutOfMemory`, `TooLarge` and `Os(code)`. Use explicit `close()` to observe cleanup failures; drop only attempts resource release.

## Hardware and memory

Firmware/hardware tokens have `unsafe` constructors: callers must guarantee exclusivity and compatible machine state. Do not access registers directly from OS-9 applications. Interrupt callbacks obey the documented contract and must not introduce allocation or improper firmware reentry.

`alloc` enables upstream collections and requires an application-configured allocator. The runtime macro installs the handlers described in the existing guide; do not install two allocators or panic handlers. `HashMap`, atomics and `Arc` have separate features. Reserved heap, used memory and stack are different quantities.

## Low-level OS-9 sessions

`device::Session::new(file, raw_input)` owns its file and saves SCF options. Raw input disables terminal processing for byte reads; explicit `close` restores options and closes the file, and drop attempts the same cleanup. `Session::read` uses the runtime's native I/O path without involving a terminal renderer.

`Mappings::new(level)` snapshots the process DAT on Level 2. Call `record()` immediately after a driver service that can create mappings, including when that service returns an error; `release()` frees only the newly owned mappings. A standalone `Mappings` value requires explicit `release()`; video/text guards arrange this cleanup themselves. Maintain exclusive ownership while tracking mappings, and never release a mapping while a surface borrows it.

`stat`, `word`, `output` and `status` expose native service packets and error translation. They do not validate that an arbitrary path is a VDG driver. The higher-level video/text guards provide that workflow; their unsafe constructors require a compatible, exclusive device. Native glue retains historical `coco_console_os9_*` symbol names for linking, without a Rust dependency on `coco-console`.

## Mathematics

BASIC09 REAL and Color BASIC's five-byte float are different formats. Conversions and operations report domain, range and representation errors. `hypot`, `gamma` and `ln_gamma` remain outside Level 1 support; compact experiments were not adopted. See [BASIC09 REAL source contracts](../../crates/coco-runtime/src/os9/basic09.rs).

## Complete examples

- [Text output](../../examples/runtime-io/src/lib.rs).
- [Create and read back a file](../../examples/runtime-files/src/lib.rs).
- [Blocking and nonblocking input](../../examples/runtime-input/src/lib.rs).
- [Firmware, joystick and audio](../../examples/firmware/src/lib.rs).
- [Collections and allocation](../../examples/standard/src/lib.rs).
- [Atomics](../../examples/atomics/src/lib.rs).

Keyboard programs wait for a key. Files and clocks may be unavailable on cartridge targets; this is reported as an error, not silently emulated.

Feature `swap` adds [whole-buffer save/restore and paged disk storage](swap.md). The [all-RAM profile](all-ram.md) preserves firmware workspace and temporarily maps ROM for service calls.
