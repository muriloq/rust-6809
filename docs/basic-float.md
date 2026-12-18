# Color BASIC floating point from Rust

`coco_runtime::basic::BasicFloat` stores Color BASIC's packed five-byte number format. It is not IEEE-754, BCD, Rust `f32`, or Rust `f64`. The bytes contain a biased exponent and a sign bit with 31 stored fraction bits; the normalized leading bit is implicit. Color BASIC's working accumulator has extra rounding state.

`Firmware::float_math()` exposes the base Color BASIC arithmetic package. `Firmware::extended_float_math()` additionally checks for the Extended Color BASIC 1.1 ROM signature and its function table, then provides:

| Rust method | BASIC function | Notes |
|---|---|---|
| `sin`, `cos`, `tan` | `SIN`, `COS`, `TAN` | Angles are radians |
| `atan` | `ATN` | Result is radians |
| `exp` | `EXP` | Returns `FloatOutOfRange` for inputs outside the guarded input range |
| `log` | `LOG` | Natural logarithm; zero and negative inputs return `FloatDomain` |
| `sqrt` | `SQR` | Negative inputs return `FloatDomain` |
| `fix` | `FIX` | Truncates toward zero |

The Extended BASIC entrypoints are fixed to the checked ECB 1.1 ROM: `$8378`, `$8381`, `$83B0`, `$84F2`, `$8446`, `$8480`, and `$8524`. `SIN` uses the Color BASIC entry `$BF78`. The assembly bridge unpacks into BASIC's accumulator, clears the interpreter's `RELFLG` before trig calls, invokes the ROM routine, and packs the result. Interrupt state, direct page, and registers are restored around calls. The public function table and routine descriptions are documented in [the ToolShed Extended BASIC ROM listing](https://github.com/n6il/toolshed/blob/master/cocoroms/extbas.asm); Color BASIC's base `SIN` entry is `$BF78` ([Color BASIC Unravelled II](https://computerarcheology.com/CoCo/color-basic-unravelled.pdf#page=43)).

`BasicFloat::PI` and `BasicFloat::E` are packed constants rounded to the nearest representable five-byte values:

- `PI`: `82 49 0F DA A2`
- `E`: `82 2D F8 54 59`

Zero inputs to `SIN`, `COS`, `TAN`, and `ATN` return their exact mathematical results directly; this avoids relying on stale mantissa bytes in BASIC's accumulator when its exponent is zero. Domain and range errors are Rust `Result` values so invalid arguments do not enter BASIC's interactive error handler. ROM floating point remains finite and has roughly nine decimal digits of precision. Trigonometric routines inherit the numerical accuracy and argument-reduction limits of the installed BASIC ROM.

The wrappers require Color BASIC and Extended Color BASIC to remain mapped while called. The runtime currently recognizes the ECB 1.1 entry table; other ECB revisions are unsupported until their entrypoints are checked and tested. This API does not implement Rust floating-point operators or IEEE conversion.

## Regression coverage

Run the host and CoCo smoke paths with:

```sh
python3 -m unittest tests.unit.test_basic_float_types
python3 tools/smoke.py --manifest tests/firmware_cases.json --case runtime_basic_float_math --target rom
python3 tools/smoke.py --manifest tests/firmware_cases.json --case runtime_basic_float_math --target decb
```

The shared vectors exercise all eight Extended BASIC functions, `PI`, `E`, runtime-supplied arguments, and invalid `LOG`/`SQR` domains. Results are checked against explicit packed-byte expectations on host and XRoar. The new case passes on ROM and Disk BASIC at O0/O2.
