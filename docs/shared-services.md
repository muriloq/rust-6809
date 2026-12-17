# Shared no_std / std platform services

The active qualification targets are a 64 KiB CoCo 1/2 with Disk BASIC or
HDB-DOS/IDE and NitrOS-9 Level I, plus CoCo 3 NitrOS-9 Level II.
ROM and Level III are outside this increment.

`coco-runtime` remains a real `#![no_std]` crate, using the pinned Rust frontend,
core and optional alloc. `tools/platform_services.py` builds the same native
`libcoco_platform.a` for it and the CoCo std port. Existing `coco_std_*` C symbol
names are retained for ABI compatibility; they do not require Rust std.
The banked BASIC variant uses the existing ROM access gates. The .dsk format,
BASIC loader, OS-9 module format, startup ABI and result transport are unchanged.
HDB-DOS execution wraps the existing .dsk volume in the existing IDE container.

| Facility | Disk BASIC / HDB-DOS | NitrOS-9 I / II |
|---|---|---|
| Owned File, close errors, Drop | Shared native descriptor table | Kernel paths |
| Read/write, OpenOptions, clone | Independent opens; clones share cursor | Kernel opens/dup; clones share cursor |
| Seek, length, zero extension, metadata, rename, remove | Flat RS-DOS files | RBF files |
| Directory iteration | Root/volume only; separate legacy handle namespace | Kernel directories |
| Readonly permission | Setting true is Unsupported | Verified OS-9 attribute bridge |
| sync_all | Existing sector/FAT write-back; no power-loss guarantee | Unsupported: no portable durability service |
| CRT arguments, current directory | No process arguments or hierarchical cwd API | Shared immutable CRT capture and kernel cwd |
| Fork/Wait | Unavailable | Exclusive ProcessManager, one outstanding child |

The Rust `std::fs::File` owns a runtime File and delegates its descriptor
lifetime, read/write, seeking, cloning, length and permissions to it. Both
interfaces use PathBuffer and the same native services. std preserves its
Path/OsString adapters and standard error types. Console inheritance remains
separate from owned file descriptors; directory handles must use their own
close operation on DECB.

Paths occupy at most 127 ASCII bytes plus a NUL. Disk BASIC drive paths such as
`0:/FILE.BIN` become `FILE.BIN:0`; subdirectories are rejected. Native filesystem
limits, including 8.3 names, still apply. Native positions and sizes are u32;
the Rust u64/i64 seek API checks conversion and underflow. Reads and writes are
bounded to 32767 bytes per native call. Optional allocating `fs::read` retains
its explicit 16384-byte default cap; `read_limited` selects a different cap.

OS-9 no_std programs launched through `cargo_coco.py` capture CRT argc/argv
before calling Rust. A custom entry must call unsafe `env::init_args` once,
while providing immutable NUL-terminated strings that live for the process.
`env::args()` is an exact-size, double-ended borrowed CStr iterator requiring
no allocation. std allocates OsString/String only in its own adapters.
`env::current_dir(&mut buffer)` uses caller storage and returns a borrowed str.

OS-9 `process::os9::ProcessManager` is also available through the platform
extension `std::os::os9::process`. Unsafe `claim()` requires exclusive ownership
of all Fork/Wait operations and no preexisting children. A manager permits one
outstanding child; successful Wait verifies its PID, reports its exit code and
clears ownership. Kernel errors and unexpected children remain explicit errors.
Drop neither kills nor waits. Module names are CStr; parameter bytes must end
in CR. This implements no shell parsing, pipes, signals, automatic child reap,
or standard `std::process::Command`. BASIC remains single process.

Build and run the available service smoke suite with:

```sh
python3 tools/test_shared_services.py --output build/shared-services-check --jobs 4
```

Use a fresh output directory. `--reuse-build` reuses installed sysroots but still
runs fresh host/compiler/emulator checks. `--reuse-build --resume` can reuse
completed execution stages after an interrupted run; unit/backend checks and
source/result audits run again. XRoar, CoCo firmware, HDB-DOS firmware
sources and boot disks are the existing local prerequisites. This command tests
only the active targets above. `cargo_coco.py --target decb|os9` also builds and
records the common archive; Cargo watches its bytes via the runtime build script.

The suite checks runtime file/descriptor operations, deliberately colliding
DECB directory/file descriptor numbers, OS-9 arguments/cwd, and actual Fork/Wait.
The Fork child is an independent C entry returning 37, rather than the Rust
caller computing its own expected status. Host and target use the same Rust
case bodies with platform adapters; explicit target vectors are the primary
oracle. Existing std behavior and OS-9 service cases run at O0/O2, including
negative controls, along with the older no_std services, backend/unit checks,
API compatibility, and a deliberately wrong directory-close mutation. The
mutation must fail with result 7 on both vectors; it never changes runtime code.

The new combined cases use the existing compact LTO mode: application O0
functions retain optnone while dependencies are optimized for size. The older
`services_files` case also uses compact LTO, and its DECB runtime selects
optimization z explicitly, even for an O0 application; its expected values and body are unchanged. A completely
unoptimized combined file runtime exceeds the original below-$8000 DECB layout.
This qualification is not a claim that every unoptimized application fits 64 KiB.

Generated sources, compiler diagnostics, .s/.ll, maps, runtime vectors, private
.dsk/.img copies, emulator logs and completion/result evidence remain under the
chosen output directory. API inventory presence is separate from execution
coverage. Its schema 3 ignores compiler-local DefId indices/private impl
numbering, retaining type spelling, lifetime binder indices and trait bounds.
The prior API oracle was migrated from old exports proven to match every old
fingerprint, rather than regenerated from the new implementation.

The current [qualified results](../tests/results/shared-services-2026-12-15.json)
record 216 Python unit tests, 16 host runtime tests, 42 native configurations
and 60 std configurations, totaling 156 verified target executions. The
negative directory-close mutation was detected on both vectors. No previous
public APIs were removed or changed; OS-9 gained 18 extension paths. Raw
artifacts and reaudited execution snapshots are in `build/shared-services-final`.
