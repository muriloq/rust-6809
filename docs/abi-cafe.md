# ABI Cafe on the CoCo

The cartridge runner uses the upstream ABI Cafe KDL corpus, C/Rust generators
and checker from revision `94d38030419eb00a1ba80e5e2b4d763dcee58db4`.
The small pinned patch exports each generated function and feeds target traces
back to its checker. The host ABI Cafe build uses the pinned bootstrap Rust
toolchain and Cargo lockfile.

The matrix tests Rust calling C and C calling Rust with both the release Clang
from `.sources/mc6809` and the patched Clang from `build/llvm`. It also tests all
four C-to-C pairings between those compilers, at `-O0` and `-O2`. Rust and C
compile into separate objects. All runs use the MC6809 CoCo cartridge profile
with XRoar, the C calling convention and C layout. One ROM contains one KDL
function. The cartridge transport is built with `-Os` to leave space for the
generated caller and callee. The requested optimization levels govern their own objects. Identical ROMs with identical trace addresses can share an execution.
Each pairing still goes through the checker.

## Run

Use the normal ROM toolchain and sysroot setup, the host bootstrap toolchain,
XRoar and the two CoCo ROMs. The first invocation downloads the pinned ABI Cafe
archive and Cargo dependencies. The resulting host binary is cached by revision
and patch hash under `build/abi-cafe/tool`.

```sh
.tools/venv/bin/python tools/test_abi_cafe.py --case mc6809-controls \
  --output build/abi-cafe/controls
.tools/venv/bin/python tools/test_abi_cafe.py \
  --output build/abi-cafe/corpus --jobs 8
```

Use a fresh output directory every time. Select a test, function or glob with
`--case 'u16::*'` and a direction and optimization level with
`--pair rust-to-upstream --level 0`. The synthetic scalar, stack, aggregate
and Boolean controls are under `tests/abi-cafe`. The default value pattern
is the upstream deterministic graffiti generator. The scalar negative
control changes a callee observation in actual target code and must be
reported as a mismatch by the upstream checker.

## Evidence

`inventory.json` lists all functions and generated sources or generator
diagnostics. `provenance.json` lists the revisions and hashes of the actual
compilers, linker and emulator. Each case directory retains compiler and link
commands, objects, ROM, and where available the raw and decoded callback
traces. `summary.json` reports the result for every selected function,
compiler pairing and optimization level. Some signatures require C types
outside the current MC6809 profile, in particular C 128-bit integers and C
16-bit or 128-bit floating point.

The cartridge records field bytes in target order and the upstream checker
reads synthetic tags in big-endian order. A result also requires normal
completion, the stack canary and restored S and DP, one function entry from
each side, and all expected field records. The report distinguishes target
ABI mismatches, compilation and linking errors, oversized ROMs, timed-out
or invalid emulator runs, and unsupported signatures. A probe that depends
on a working callback transport can yield an emulator or trace failure
before the checker has sufficient evidence to classify an ABI mismatch.

## First campaign

The full campaign inventoried 2,563 functions and recorded 41,008 matrix
entries. The consolidated ledger in `build/abi-cafe/summary-final.json`
records 28,492 passing entries, 12,512 unsupported entries and four ROM size
limits. The separate negative control detected the injected mismatch.
The checked entries had zero caller/callee disagreements.

The first run used a 2 KiB trace buffer. A 4 KiB buffer resolved 96
transport failures in the `RefArray` group. Building the transport for
size let another 34 `SimpleStruct` entries fit while retaining the
requested optimization on both sides of every call. In the final ledger,
`struct_in_15` and `struct_in_16` exceeded the cartridge ROM window
with the Rust caller at `-O0` and either C compiler. The four link logs are
in `build/abi-cafe/simple-struct-large/cases/`. Each retried entry in the
ledger includes the original attempt and the artifact location of the retry.

## Compact cartridge callbacks

The MC6809 generator uses direct calls to the cartridge recorder, with a
one-byte side identifier and 16-bit indices and sizes. The recorder still
emits the same trace format and the checker still sees every field. The
standalone host ABI Cafe retains its original callback interfaces.

The compact transport leaves the KDL signatures, test values, and the test
objects' optimization levels intact. Both C compilers produced the same
linked section sizes for the formerly oversized Rust-to-C cases.

| `SimpleStruct` at `-O0` | Previous `.text` bytes | Compact `.text` bytes |
|---|---:|---:|
| `struct_in_15` | 16,429 | 9,501 |
| `struct_in_16` | 17,464 | 10,138 |

All four formerly oversized combinations passed in XRoar with their
original signatures and values. The validation in
`build/abi-cafe/compact-callbacks/summary.json` records 1,136 passes for
`SimpleStruct`, 1,104 for `RefArray`, and 64 baseline passes plus one
detected mismatch in the controls.
