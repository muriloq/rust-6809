# BASIC09 REAL mathematics

`coco_runtime::os9::basic09` exposes BASIC09's five-byte REAL representation
and a Rust `Math` facade. It does not call into a running BASIC09 interpreter:
the facade converts REAL values to the target's binary64 calling format,
calls the pinned software `libm` implementation bundled in the OS-9 sysroot,
then rounds the result back to BASIC09 REAL (31 significant magnitude bits).
This format and its rounding differ from Color BASIC's five-byte decimal
floating point and from IEEE binary32.

The facade supports arithmetic, `pow`, absolute value, `INT`/`FIX`, and these
transcendental families:

| Family | Rust methods |
| --- | --- |
| Circular and inverse | `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `atan2`, `sin_cos` |
| Hyperbolic and inverse | `sinh`, `cosh`, `tanh`, `asinh`, `acosh`, `atanh` |
| Exponential and logarithmic | `exp`, `exp2`, `exp_m1`, `log`, `log2`, `log10`, `ln_1p` |
| Roots and distance | `sqrt`, `cbrt`, `hypot` |
| Error and gamma | `erf`, `erfc`, `gamma`, `ln_gamma` |

**Level 1 excludes `hypot`, `gamma`, and `ln_gamma`.** These three remain in
the Level 2 support and test matrix. Their grouped and individual test manifests
declare `os9_levels: [2]`; the runner records Level 1 configurations as `SKIPPED`
and does not compile or execute them. The experimental compact formulas below
have not been adopted.

Trigonometric methods use radians. Methods return `Result<_, Error>`: invalid
real domains and gamma poles return `Domain`; non-finite results, values
outside the BASIC09 exponent range, and integer conversion overflow are
reported separately. `gamma` and `ln_gamma` use a nine-coefficient Lanczos
approximation (`g = 7`), accurate beyond BASIC09 REAL's 31-bit significand.
`ln_gamma` returns `ln(abs(Gamma(x)))`; it does not return the sign of Gamma.

The ordinary OS-9 process has a 64 KiB address space, and the regression
runner also loads the 8 KiB FPO9 module for floating-point support. The original
standard-library tests for `hypot`, `gamma`, and `ln_gamma` exceeded that combined
budget. Smaller freestanding tests now exercise those same methods without the
Rust standard I/O and formatting code. They snapshot the actual `basic09.rs`
source into each build, use native `read`/`write`, and explicitly link the SDK C
and OS-9 services, the multiplication helper, and the math panic bridge.

On 2026-12-18 all **12 configurations passed**: three functions at O0/O2 on
NitrOS-9 Level 2 and Tandy OS-9 Level 2. Each run receives selectors from a binary
input file and checks fixed, independently rounded five-byte REAL references.
Comparisons allow two REAL ULPs; zero and domain errors are exact. `hypot` covers
five cases, including negative operands, zero and `sqrt(2)`. Each gamma test
covers eight cases: positive integers, half-integers, negative reflection, and
poles at zero and a negative integer. That is **84 value/domain checks** across
the four platform/optimization combinations. Required linked math symbols and
the supervisor's output-suppression negative controls are also checked.

| Test | O0 module bytes | O2 module bytes |
| --- | ---: | ---: |
| `hypot` | 39,377 | 36,928 |
| `gamma` | 43,001 | 40,384 |
| `ln_gamma` | 38,253 | 35,608 |

The O2 tests declare 3,182 bytes of process data; O0 declares 3,254–3,302 bytes.
These include a 3,072-byte stack and no heap. They are declared reservations,
not measured peak stack use.
Including page rounding and FPO9, the largest test occupies 54,528 bytes of
the process address space. These cases qualify Level 2.
[Recorded results](../tests/results/basic09-small-2026-12-18.json) include hashes,
footprints, inputs and per-configuration outcomes.

Reproduce with:

```sh
python3 tools/test_std_os9.py --manifest tests/basic09_small.json \
  --output build/basic09-small-check --profile nitros9-l2 tandy-l2 \
  --opt 0 2 --jobs 4
```

Use a fresh output directory. `sin_cos` has host unit coverage but no separate
OS-9 case yet. Every other listed method has an independent OS-9 execution at
O0/O2 in the existing standard-library suite.

## Individual tests

`tests/basic09_individual.json` splits those 21 checks into **21 separate source
files and executables**: five for `hypot`, eight for `gamma`, and eight for
`ln_gamma`. Each program performs one value or domain assertion and emits its
own case name. The actual operands arrive as five-byte REAL values from binary
stdin (ten bytes for `hypot`), preventing constant folding of the calculation.
The grouped tests above are retained with their original qualification evidence.

Regenerate the individual files and run the suite with:

```sh
python3 tools/generate_basic09_individual_tests.py
python3 tools/test_std_os9.py --manifest tests/basic09_individual.json \
  --output build/basic09-individual-check --profile nitros9-l2 --opt 0 2
```

To run just one check, add `--cases basic09_gamma_half`,
`--cases basic09_hypot_3_4`, or another ID from the manifest. Use
`--profile nitros9-l2` for Level 2. Selecting `--profile nitros9-l1` records
these cases as skipped under the current support policy.

The independent packed references are checked against host math, and generation
is idempotent. The target results are recorded separately in
[individual-test evidence](../tests/results/basic09-individual-2026-12-18.json):
all **42 NitrOS-9 Level 2 executions passed** (21 cases at O0/O2). All **42
Level 1 launch attempts** returned error 207 before the math checks ran. That
historical campaign predates the Level 1 exclusions; current runs skip those
configurations and retain the Level 2 executions.

## Level 1 verification

The same three tests were tried at O0/O2 on the supplied **64 KiB NitrOS-9
Level 1** boot profile. All six attempts were rejected during process creation
with OS-9 error **207 (`E$MemFul`)**, before any math checks ran. Their O2 module
sizes on Level 1 are 36,892 bytes (`hypot`), 40,348 bytes (`gamma`) and 35,572
bytes (`ln_gamma`), excluding process data, FPO9 and the resident system.

All six unchanged binaries were retried with the supervisor's extra memory
request reduced from 4,096 bytes to zero; they still received error 207.
The supervisor itself still requires code and process data. A smaller `log`
control using the same source snapshot, native I/O, math archive and FPO9 passed
at O0/O2, confirming that the Level 1 math test path works for a smaller program.
The output-suppression negative control also behaved as expected.

Consequently `hypot`, `gamma` and `ln_gamma` remain **unqualified on Level 1**:
the observed failure is a memory limit, not a numerical mismatch.
[Level 1 evidence](../tests/results/basic09-small-level1-2026-12-18.json)
records the failed launch packets, module footprints, retry details and the
successful control. No math implementation changes were made for this check.

Check the current Level 1 exclusions with:

```sh
python3 tools/test_std_os9.py --manifest tests/basic09_small.json \
  --output build/basic09-small-level1-check --profile nitros9-l1 \
  --opt 0 2 --jobs 3
```

This command reports `SKIPPED`, with no compilation or emulator execution.
Mixed Level 1/2 runs execute only the Level 2 cases. Existing historical evidence
is retained unchanged.

## Level 1 optimization experiment

An isolated copy of the implementation demonstrates two substantial size
reductions. The production `Math` source remains unchanged.

* A scaled `hypot`, `max * sqrt(1 + (min / max)^2)`, with explicit zero handling,
  removes the general `hypot` implementation and its FMA dependency.
* A dedicated `sin(pi*x)` for gamma reflection reduces the fractional part
  before evaluating a polynomial on `[0, pi/2]`. This removes the general sine
  argument-reduction routines. A noninteger BASIC09 REAL has magnitude below
  `2^30`, allowing bounded integer/parity handling in this particular path.

| Level 1 O2 module | Current bytes | Prototype bytes | Saved bytes |
| --- | ---: | ---: | ---: |
| `hypot` | 36,892 | 13,846 | 23,046 |
| `gamma` | 40,348 | 19,872 | 20,476 |
| `ln_gamma` | 35,572 | 15,090 | 20,482 |

All 21 grouped checks pass with the prototype on NitrOS-9 Level 1 and Level 2
at O2. The stack reservation remains 3,072 bytes and no Rust heap is used.
At O0 on Level 1, `hypot` and `ln_gamma` also pass. The `gamma` prototype still
exits with error 207 before entering main, including with the supervisor's extra
memory request set to zero.

These are experimental formulas, not a qualified replacement. Accuracy near
overflow/underflow boundaries, gamma poles and log-gamma zeros needs broader
validation. Replacing the internal calculations with IEEE `f32` would lose
precision relative to BASIC09 REAL's 31 significant bits.
[Prototype evidence](../tests/results/basic09-level1-optimization-probe-2026-12-18.json)
includes the patch, hashes, sizes, passing executions and the remaining O0
startup failure. The existing native math archive already uses size
optimization and LTO; these savings come from changing the algorithms.
