# OS-9 std process context and file permissions

This increment adds real kernel-backed working-directory operations, startup
arguments and writable/read-only attribute changes. Disk BASIC keeps its flat,
single-process interface; these process-context APIs are compiled only for OS-9.
The assembler, CRT, executable format and .dsk pipeline are reused.

| API | Disk BASIC/HDB-DOS | OS-9 |
|---|---|---|
| `env::args`, `args_os`, `Args`, `ArgsOs` | Not exported | Captured from the existing CRT before Rust main |
| `env::current_dir` | Not exported | Existing kernel/path reconstruction |
| `env::set_current_dir` | Not exported | `I$ChgDir`, data directory only |
| `File::set_permissions`, `fs::set_permissions` | Flat-FS limitations unchanged | Native attribute change plus readback |
| Environment variables | Not exported | Not exported; no fabricated Unix environment |
| `process::Command` / `Child` | Not exported | Not exported in this increment |
| `io::pipe` | Explicit `Unsupported` | Explicit `Unsupported` pending endpoint qualification |

Arguments are initialized once from `lang_start`'s actual argc/argv. The pinned
CRT owns the NUL-terminated strings through main. Iterators have independent
front/back indices, support exact length and fused exhaustion, and copy strings
only as requested. `ArgsOs` retains raw OS string bytes; `Args` panics for invalid
UTF-8, following Rust's API contract. They are not made thread-safe. These are
native CRT argument semantics, not a newly invented shell quoting parser.

`set_current_dir` validates the path, propagates kernel errors and changes the
process data directory. It leaves the execution directory alone. Subsequent file
opens, `current_dir` and `path::absolute` use the new directory. Tests exercise
missing paths, a file used as a directory, restoration and relative file writes.

Permissions change the owner/public write bits only. Read, execute, shared,
directory, owner and date fields are retained. `set_readonly(false)` enables both
write classes, analogous to making a Unix file writable for all classes through
Rust's portable boolean API. No Unix permission extension is claimed.

Newer kernels use `SS.Attr`. The available older NitrOS-9 Level I boot lacks it,
so `ENOSYS` alone permits fallback to `SS.FD` using the original descriptor
fields. Permission-denied errors do not take the fallback. Both paths read the
attributes back before reporting success. A kernel which silently ignores an
attribute update returns `Unsupported`; a successful SetStt alone is insufficient.
Mocked-kernel unit tests cover both paths, ignored updates, error preservation and
invalid descriptors. Execution tests query the physical attributes through an
independent native probe and verify the resulting file bytes externally.

This does not change `remove_dir`'s safe use of native directory checks. Its
existing `SS.Attr` dependency can remain unsupported on old Level I kernels.
Test directories live on fresh private images and may remain there; tests do not
bypass root/nonempty-directory protections to perform fixture cleanup.

## Execution contracts

```sh
python3 tools/build_std.py --platform decb
python3 tools/build_std.py --platform os9
python3 tools/test_std_contracts.py --output build/std-contracts-check --jobs 4
```

Five shared cases cover 129-byte binary files and boundary reads/seeks, invalid
UTF-8 without modifying the original String, interruption/short-write handling,
EOF, capacity overflow, actual allocator failure and recovery, and file errors
followed by successful I/O. The same Rust bodies run on the host, Disk BASIC,
HDB-DOS and all five OS-9 profiles at O0/O2. Expected .dsk file bytes are checked
independently after execution. Host allocation failure is injected only for the
same 30000-byte request that exceeds the target's bounded arena.

Five further cases exercise OS-9 file/directory attributes, working-directory
changes, absolute paths after chdir, no extra arguments and two real arguments.
The supervisor supplies `alpha Z9` through `F$Fork`; the host receives identical
logical arguments through its normal process adapter. No guest result/argument
memory is injected. The test-only transport accepts bounded printable words,
rejecting ambiguous quoting/control characters instead of silently changing them.

Every Level I case retains the 32 KiB process-footprint limit, a 2 KiB stack
reservation and zero additional memory request. Directory/absolute-path assertions
are split into two executables so O0 fits without reducing coverage. The cwd case
has an explicit 360 simulated-second budget. Earlier bounded attempts retained
PASS and EXIT 0 but stopped before final DONE: 120 seconds was insufficient for
Level I O0; 180 also reduced CoCo 3's existing default, and 240 was still too
short for Tandy Level II. A read-only GDB completion watchpoint with periodic
32-bit counter sampling measured whole-run O0 completion at 259.031 simulated
seconds on Tandy Level II and 191.431 on Tandy windowing. The 360-second budget
has margin over the measured maximum; all result/completion assertions and host
watchdogs remain unchanged. This is boot + test + finalizer elapsed time, not
CPU-cycle benchmarking. Disk checks and a byte comparison of the finalizer found
no new filesystem corruption. The failed runs and timing diagnostic are kept.
Both optimization levels and all profiles use the same manifest expectations.

Two private link mutations turn chmod into a no-op or corrupt binary reads.
Each must produce verified guest completion with panic 101 at O0/O2. Compile
failure, runner failure, missing output and timeout do not count as detection.
The ordinary console-output negative controls remain enabled as well.

## Processes and pipes: assessment

OS-9 already provides `F$Fork`, `F$Wait` and path duplication; this repository's
supervisor actually uses them. A Rust `Command` implementation additionally
needs qualified child path inheritance/redirection, execution-directory lookup,
argument marshalling, exit/wait ownership and failure cleanup. Those API types
remain absent rather than exposing incomplete success paths.

The pinned NitrOS-9 source includes PipeMan, with its own blocking/open/close
semantics. That alone does not prove each boot image has the necessary manager
and descriptor, or that duplicated read/write endpoints have Rust's expected
EOF and broken-pipe behavior. The next pipe increment needs per-profile module
availability, binary transfer, closing either endpoint, EOF, full-buffer blocking
and child inheritance tests. `io::pipe` therefore continues to return Unsupported.
No threads, unwinding, networking or clocks were added here.

The [boot-module inspection](../tests/results/os9-pipe-boot-2026-12-15.json)
retains exact boot hashes and Toolshed module listings:

| Boot profile inspected | PipeMan in OS9Boot |
|---|---|
| NitrOS-9 Level I | No |
| NitrOS-9 Level II | No |
| Tandy Level II | Yes, plus Piper and Pipe |
| Tandy Level II beta | Yes, plus Piper and Pipe |
| Tandy windowing | Yes, plus Piper and Pipe |

Absence from OS9Boot does not exclude later loading a manager from disk. Module
presence likewise does not establish working Rust pipe endpoints. Enabling a
new manager on Level I also needs a fresh RAM-budget measurement.

The [2026-12-15 qualification](../tests/results/std-expansion-2026-12-15.json)
contains the O0/O2 service matrix, bounded footprints, assembly-call checks and
source hashes. The [completion timing](../tests/results/os9-cwd-completion-2026-12-15.json)
retains the measured master-event counts and a command to reproduce the
read-only diagnostic.
