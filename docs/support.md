# Support and verification

The target order is Disk BASIC, cartridge ROM, then OS-9. Results in `build/results` are the source of truth for executed cases. An enabled capability is not necessarily verified until its target runs pass.

| Capability | Coverage |
| --- | --- |
| Constants, arguments, locals, calls, nested calls | Shared runtime-vector cases |
| Byte carry/borrow, wrapping, signed/unsigned comparisons, casts | Boundary-focused cases |
| Branches, long branches, loops, match, short circuit | Both branch outcomes and zero/one/many iterations |
| References, arrays, slices, struct mutation | Shared memory cases |
| Aggregate return, function pointers, register preservation | Rust cases plus independent assembly probes |
| Wider shifts, multiplication, division and remainder | Explicit `u32` vectors; exceptional division handled explicitly |
| Option, Result, generics, trait dispatch, drop | Shared Rust-lowering cases |
| Pointer width | Separate 16-bit target and host expectations |
| Panic | Separate intentional bounds-panic suite |
| Layout, ABI IR, static endianness, instruction subset | Focused compiler-interface checks |
| Allocation, formatting, floating point, unwinding, threads, std | Outside initial supported/tested scope |
| Core configuration | Real core with floating parsing/formatting and 128-bit formatting excluded; unrestricted core is not claimed |
| 128-bit arithmetic | Not supported; backend diagnostics/link failures remain explicit |
| Rust inline assembly | Unsupported; diagnostic required |
| Cartridge ROM | Full shared suite at O0/O2; RAM initialization, stack guard, restored S/DP, mapped ROM integrity |
| OS-9 Level 1 | Restricted core builds; real NitrOS-9 boot, child exit status, process/DP/stack checks, static-pointer and code/data relocation probes |

Host-only success does not establish target correctness. Pipeline control programs written in C are reported separately from Rust cases.

All three executable targets use the same 47 ordinary cases plus one separate panic case, at O0/O2. Each target has 96 case/configuration checks and 248 base vectors. OS-9 replays 18 additional vectors under a second layout, requiring the same module to work with both code and data relocated.

Results in `build/results/{decb,rom,os9}-summary.json` retain actual vector outcomes; expected panics require an observed Rust panic path, with a separate `verified` field. OS-9 also requires exit 101 and the panic marker; a generic nonzero child exit does not pass.

The earlier isolated no_core OS-9 probe remains available, but its module-structure checks are excluded from shared runtime totals. OS-9 Level 2 and broad operating-system API compatibility remain unverified. Core's floating/128-bit formatting restrictions and the other exclusions above still apply.

## Verified results, 2026-12-12

The rebuilt toolchain and the complete `python3 tools/smoke.py` command both exited successfully. All 16 pipeline unit tests and the focused backend checks passed.

| Target | Passed case/configuration checks | Verified runtime vectors |
| --- | ---: | ---: |
| Disk BASIC `.dsk` | 96 / 96 | 248 / 248 |
| Cartridge `.rom` | 96 / 96 | 248 / 248 |
| NitrOS-9 Level 1 `.dsk` | 96 / 96 | 266 / 266 |
| Total | 288 / 288 | 762 / 762 |

These vectors include six expected Rust panics, retained as `PANIC_OR_TRAP` with `verified=true`. The OS-9 total includes 18 additional relocation executions. In the optimized relocation probes, the process data base moved from `$1B00` to `$2300`; the same child module's code entry also moved by `$0700`. Both layouts preserved U/DP/S and produced the declared results, including an initialized static pointer.

Local evidence: `build/smoke-final-verified.log`, `build/os9-reproduce-build.log`, `build/results/verified-summary.json`, and the per-target/per-vector reports. Earlier failures and their artifacts remain under `build/failures` and `build/os9-debug`.
