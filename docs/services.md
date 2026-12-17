# CoCo platform services

The active HDB-DOS / NitrOS-9 I/II service unification and qualification command
are documented in [shared services](shared-services.md).

The separate [Disk BASIC std port](std-diskbasic.md) now provides a real `std`
crate. This document describes the existing `coco-runtime` services used by
freestanding ROM/DECB/OS-9 applications.

`coco-runtime` supplies `std`-style services to real `#![no_std]` Rust programs.
It uses upstream `core` and `alloc`; it does not implement upstream Rust `std`
or make `use std::...` work. The pinned compiler and existing executable/disk
packaging and loaders are retained.

| Service | Cartridge ROM | Disk BASIC, 64 KiB | OS-9 / NitrOS-9 |
|---|---|---|---|
| `Vec`, `String`, `Box`, `Rc`, `Weak`, `BTreeMap` | Upstream alloc, bounded heap | Upstream alloc, bounded heap | Upstream alloc, bounded heap |
| `HashMap` | Available for further validation | Pinned scalar hashbrown + explicit hasher | Same |
| Allocation failure | Application handler/halt | Message, status 102, return to BASIC | Message, process exit 102 |
| Panic reporting | No standard stream; halt | Message/location, status 101, return to BASIC | Message/location, process exit 101 |
| `Console`, formatting | Direct 32x16 screen, wrap/scroll | Firmware console | Inherited paths or owned file |
| `stdin()`, `stdout()`, `stderr()`, `println!`, `eprintln!` | Unsupported; use owned Console | Keyboard and screen; stderr shares screen | Inherited paths 0, 1, 2; redirection |
| `File::open/create/read/write/close`, `remove_file` | Unsupported | RS-DOS binary sequential files | Native sequential files |
| `fs::read`, `read_limited`, `write` | Unsupported | Yes, explicit RAM limits | Yes, explicit RAM limits |
| `fs::read_dir` | Unsupported | Flat root directory | Hierarchical native directories |
| `time::calendar`, `sleep_ticks` | Unsupported | Unsupported | F$Time / F$Sleep |
| `Arc`, software atomics | Outside current scope | Optional [interrupt-exclusion implementation](atomics-and-arc.md); deferred IRQ releases | Optional [private-process provider](atomics-and-arc.md), with deferred/polled signals |
| Threads, networking, unwinding | Not provided | Not provided | Not provided |

## Heap and collections

The crate has no enabled features by default, preserving applications that do
not allocate. Enable `alloc` to re-export real upstream collections, or `hashmap`
to also enable the vendored, dependency-free scalar hashbrown 0.17.1 build:

```toml
[dependencies]
coco-runtime = { path = "../../crates/coco-runtime", features = ["alloc", "hashmap"] }
```

```rust
#![no_std]
#![feature(alloc_error_handler)]
use coco_runtime::collections::{Vec, String, Box, Rc, BTreeMap, HashMap};
coco_runtime::application_runtime!(1024, 64);
```

The macro installs one `GlobalArena<1024,64>` allocator, an allocation-error
handler, and a panic handler. Do not define duplicate handlers/allocators.
Configure bytes and slots at compile time; bytes must divide evenly into slots.
Each slot has a 16-bit metadata entry, in addition to the payload heap. The
allocator reclaims memory; it is not a leaking bump allocator. Alignment and
fragmentation affect which requests fit. Reallocation may temporarily require
both the old and new allocations. Use `try_reserve`/other fallible APIs when an
allocation failure should be recoverable (`allocator_api` remains experimental
for upstream APIs such as `Box::try_new`). `GlobalAlloc` and the arena remain
usable directly. `GlobalArena::capacity()` reports payload capacity; its unsafe
`used_bytes()` requires excluding all allocator activity.

Allocation and global console/file operations must be serialized. IRQ and
signal handlers must not call them. Disk BASIC is treated as single-user,
single-process, on a 64 KiB machine. Its firmware ROMs remain mapped: the current
pipeline reserves $3F00 for compiler DP and $4000-$7FFF for code/data/BSS. This
is a 16 KiB application region, not a 64 KiB heap. Link assertions reject code
or BSS crossing $8000. Some larger debug builds do not fit; use release builds
rather than removing the bound. OS-9 uses per-process storage. Extra physical
CoCo 3 RAM does not turn 16-bit Rust pointers into a flat 512 KiB address space.

HashMap uses an explicit deterministic FNV-1a 32-bit `BuildHasherDefault`.
It does not claim cryptographic randomness or HashDoS resistance; use it for
trusted local keys. Logical map behavior is portable, but hash values/iteration
order are not a serialized data format. Both deliberate hash collisions and
runtime-varying integer keys have execution tests. Vendored source and licenses
are retained; ORIGIN.json pins hashes verified against the upstream .crate.

The non-generic hashbrown allocator code has an unresolved failure when
that dependency itself is built at O0 on OS-9: a 24-byte, alignment-4 request
fails while the arena reports zero used bytes. The underlying compiler/call-frame
or resource cause has not been isolated. The supported build compiles that dependency at O2,
including when application code is O0; cargo_coco.py enforces the package
profile override and the regression runner records the actual compile command.
This is a workaround, not a claim that fully O0 hashbrown is correct. The original
failure and panic diagnostic are retained under build/expanded-os9-diagnostics
and build/expanded-hash-heap-diagnostic. Aggressive inlining of one Rc workload
also exhausted the OS-9 register allocator; the regression keeps its allocation
in a separate function without removing its ownership/drop assertions.

## Console and termination

The owned ROM Console writes uppercase six-bit characters to $0400, wraps at
32 columns, and scrolls after 16 rows. It requires exclusive display ownership
and the standard text mapping. It is not a UTF-8/VT terminal. CR and LF each
advance a row. `Console::new()` is unsafe because hardware/firmware ownership
must already be established. `Console::from_file(File)` is available on OS-9.

The single-process standard-stream handles are allocation-free. Console output
translates LF to CR on DECB/OS-9; file writes remain byte-exact. Disk BASIC uses
the existing firmware console vectors, restoring DP. `stderr` shares the screen.
OS-9 preserves separate inherited paths, tested with separate binary input,
stdout and stderr files. Input can block; there is no timeout or line-editing
API. Real XRoar keyboard input is tested for Disk BASIC, not just buffer mocks.
Macros panic on output failure; `io::print`/`print_error` allow handling formatting
errors directly. Formatting errors are `core::fmt::Error`; direct I/O keeps its
runtime error.

`process::panic` reports message and file:line:column without allocating.
`process::out_of_memory` reports the requested byte count and alignment.
Both abort: destructors do not run, and open writers may be incomplete. Explicitly
close files to observe write-back errors. Disk BASIC abort restores its saved
entry stack and DP, records `coco_exit_status`, and returns through EXEC. OS-9
exits the child process. The standard example checks normal exit 0, panic 101,
and allocation failure 102. Unwinding/catch_unwind is not implemented.

## Files and directories

OS-9 uses existing native runtime calls. Disk BASIC uses its documented DSKCON
vectors at $C004/$C006 for 256-byte sectors and an original bounded RS-DOS
implementation. It does not replace the loader, assembler, disk packaging, or
firmware driver. Geometry is 35 tracks, 18 sectors, 68 nine-sector granules.
The root contains at most 72 entries, with case-normalized 8.3 names and optional
`:0` through `:3` drive suffixes. The filename character subset is letters,
digits, underscore and hyphen, with an optional extension. Root directory paths
are `.`, `/`, `:` or `0:` through `3:`; there are no subdirectories.

All BASIC files must be closed and its FAT cache clean before entering these
services. Busy firmware state is rejected. Three native handles are available;
shared opens of the same file are rejected. Directory handles count toward the
limit. FAT chains are bounded and cycle checked before destructive operations.
Empty files, exact sector/granule lengths, multi-granule files, truncation,
exhaustion and runner result canaries are tested. Files use raw binary data (directory type 1,
ASCII flag 0); BASIC formatted/record I/O conventions are not implemented.
Do not change disks with open handles. Metadata is not journaled/crash-atomic;
a media-write failure is an error and requires stopping use of that volume.

General paths are 1-127 printable ASCII bytes; NUL/CR/LF/control bytes are rejected.
Open is read-only; create is write-only with create/truncate. Reads return zero
at EOF. Exact/all helpers handle partial progress and reject early EOF/zero
writes. Requests are capped at 32767 bytes per native transfer. `File::close`
reports errors; Drop closes best-effort. Directory entries expose a borrowed
`file_name()`, omit `.` and `..`, and use no heap. There is no seek, fsync,
metadata or directory-creation API in this increment. Numeric `Error::Os` values
are opaque runtime/native errors, not portable std::io::ErrorKind values.

`fs::read` has a 16384-byte limit; `read_limited(path, limit)` supplies a different
bound. Both return TooLarge rather than successful truncation, or OutOfMemory
when fallible allocation fails. `fs::write` consumes a byte slice, writes it all,
and closes explicitly. The latter works without enabling the alloc feature.

## Reproduce and verify

Build the pinned compiler normally with `tools/build.py`. Existing installations
can replace only alloc, preserving the previous rlibs:

```
python3 tools/build_alloc.py
python3 tools/test_expanded_services.py --output build/expanded-check --jobs 8
```

The second command is the available steps 1-5 smoke suite: host units, backend
checks, the declared collection/filesystem/console matrix, the previous services
suite, prior arena/Vec/Box regressions, and actual normal/panic/OOM products.
Use a fresh output directory. Explicit sources/vectors/configurations are in
tests/expanded-services.json. `--opt 0` passed directly to smoke.py still runs
requested debug configurations, including ones known to exceed DECB or Level I
memory; they are not silently converted to optimized builds.

The declared default matrix uses O2 for larger DECB workloads, both settings for
Rc and keyboard/console tests, O2 for larger NitrOS-9 Level I workloads, and O0/O2
on the four CoCo 3 profiles. Core/alloc and hashbrown are built O2; the DECB sector
filesystem runtime is built for size with -Oz. Application O0/O2 labels describe
application compilation, not an entirely unoptimized toolchain/runtime.

Every disk-writing DECB vector executes a private copy. Retained RUST.DAT bytes
are independently decoded and matched to literal vector bytes after XRoar saves
the disk. Host sector tests run the exact C filesystem with UBSan, including
corrupt FAT, disk-full, bad-path, descriptor and media-failure cases. A large
executable can fill the stock Tandy L2 boot disk, leaving no room for completion
files. For modules above 24000 bytes, the runner removes only CMDS/basic09 and
CMDS/runb from its private copy and records that adjustment. The pristine boot
image and OS/loader remain unchanged.

Actual products come from examples/standard and are run unchanged: Disk BASIC
checks screen text, status and the BASIC return strobe; OS-9 checks independent
F$Fork/F$Wait status plus separate stdout/stderr files. No unwinding success is
inferred from the panic tests. Packaging alone remains NOT_RUN.

Earlier records such as tests/results/services-2026-12-13.json describe their
recorded source versions. This increment has separate evidence; failed bring-up
artifacts remain under their original build/expanded-* directories.

## Verified result for this increment

The supported matrix passes 65 configurations / 182 target executions. The
previous services suite adds 42 configurations / 112 executions; arena/Vec/Box
regressions add 18 configurations / 120 executions. Nine unchanged standard
example products verify normal completion, panic and OOM: release on Disk BASIC,
and application O0/O2 on NitrOS-9 Level II. Total: 423 verified target executions,
85 Python unit tests, and 15 Rust runtime unit tests. Host filesystem tests use
non-periodic sector fixtures, guard bytes and UBSan. Offline Cargo builds of the
HashMap-enabled library also pass for DECB and OS-9.

A private native-console mutant returned the requested byte count without
writing output. It completed with exit zero and was correctly rejected with
WRONG_RESULT for missing OUT=75. Production sources and artifacts were untouched.
See tests/results/services-expanded-2026-12-13.json and build/expanded-final
for sources, vectors, compiler/assembly/native logs, private media, source hashes,
completion/status packets and the negative control. Compiler/sysroot build-info
hashes were checked after the campaign. The earlier 31056-execution compiler-wide
record was not rerun or relabeled as current evidence for this library increment.
