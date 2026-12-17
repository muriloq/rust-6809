# Rust FP09 interface

`coco_runtime::fp09` is an OS-independent `no_std` API for FP09 binary32 and
binary64 arithmetic. It provides transparent `Fp32` and `Fp64` values, exact
bit conversions, IEEE classification/sign inspection, comparison,
`+ - * / %`/negation, and the standard transcendental functions exposed by
the NitrOS-9 C math interface. Transcendentals call the pinned pure-Rust
`libm` crate, so they do not call C functions or OS-9 services. The public
function set includes circular and inverse trigonometric, exponential and
logarithmic, hyperbolic and inverse hyperbolic functions, `atan2`, `pow`,
`sqrt`, `cbrt`, `hypot`, and `sin_cos`.

Basic arithmetic lowers through LLVM compiler-rt to Motorola's MC6839 FP09
package; remainder uses Rust `libm`'s software `fmod` implementation. The
NitrOS-9 C library provides a compatible math API and assembly math routines
for its C3 toolchain; this Rust implementation keeps that API surface while
using the toolchain's existing pure-Rust math algorithms instead of linking
the OS-9 C archive.

The execution mechanism depends on the image format, not on this Rust API:
bare-metal/DECB links the FP09 image statically, while OS-9 resolves the
`FPO9` module at startup. The Rust facade itself does not import OS-9 calls.
The same Rust source is usable for host checks, CoCo ROM/DECB, and OS-9.

`Fp32::to_bcd[_trunc]` and `Fp64::to_bcd[_trunc]` call MC6839 BINDEC with
1–9 or 1–17 significant digits. `Bcd26::to_fp32/to_fp64` call DECBIN. A
`Bcd26` stores the chip's 26-byte **unpacked** record (one decimal digit in
each low nibble), not packed BCD or ASCII. Raw records can be inspected and
transported on the host; the conversion methods are target-only and validate
finite input before entering DECBIN. The chip can emit NaN and infinity
records, but its manual disallows them as DECBIN input. BINDEC's regular
variants honor the FPCB rounding mode; `_trunc` selects the truncation control
block. The wrappers are in the pinned compiler-rt archives for DECB and OS-9.

## Coverage and limits

| Capability | State |
|---|---|
| IEEE binary32 and binary64 values | Implemented |
| Add, subtract, multiply, divide, negate | compiler-rt/MC6839 on target |
| Remainder | Rust `libm` software `fmod` |
| `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `atan2` | Implemented for binary32/binary64 |
| `exp`, `exp2`, `exp_m1`, `ln`, `ln_1p`, `log2`, `log10` | Implemented for binary32/binary64 |
| `sinh`, `cosh`, `tanh`, `asinh`, `acosh`, `atanh` | Implemented for binary32/binary64 |
| `pow`, `sqrt`, `cbrt`, `hypot`, `sin_cos` | Implemented for binary32/binary64 |
| Bit-preserving construction/extraction and classification | Implemented |
| MC6839 BCD conversion (`BINDEC`/`DECBIN`) | Implemented for target binary32/binary64 |
| BCD record layout/validation | Implemented (`Bcd26`, 26-byte unpacked digits) |
| OS-9 kernel API dependency in the facade | None |
| Static DECB and dynamic OS-9 FP09 provisioning | Existing pinned toolchain integration |
| FPCB exception flags, trap controls, and setting rounding mode | Not exposed |
| MC6839 extended precision | Not exposed |
| `erf`, `erfc`, and gamma family extensions | Not exposed in this increment |

The [FP09 reconstruction](https://github.com/brouhaha/fp09) contains the
6809 assembly source for Motorola's arithmetic package. The
[NitrOS-9 C libraries](https://github.com/nitros9project/nitros9-c-libs)
provide the compatible C math API; their README notes that the C3 profile
retains assembly implementations for transcendental math. This Rust port
uses the pinned pure-Rust compiler-builtins/libm algorithms for a portable
implementation instead of importing that C3 ABI. Primitive floating-point
arithmetic still uses the target's existing FP09 runtime.

## Verification

`python3 -m unittest tests.unit.test_fp09` checks the facade and numeric
references on the host. Tests in `tests/std/fp09_*.rs` supply runtime inputs
and run arithmetic and transcendental groups in separate small executables.
The binary32/binary64 cases passed at O0/O2 on DECB/XRoar with static FP09
and on NitrOS-9 L2 with the real `FPO9` module. The largest tested DECB image
is 52,324 bytes.

The BCD round-trip cases use the same runtime input on host and target; target
cases invoke BINDEC and DECBIN, validate sign/digit fields, then compare the
recovered IEEE bits. Both vectors passed at O0 and O2 on DECB/XRoar and
NitrOS-9 L2.
