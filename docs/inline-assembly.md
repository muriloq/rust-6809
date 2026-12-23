# Rust inline assembly on MC6809

The custom compiler supports the base MC6809 register contract for `asm!`,
including explicit operands, register classes, overlapping registers, ABI
clobbers and label operands. Enable `#![feature(asm_experimental_arch)]`.
Labels combined with outputs additionally require
`#![feature(asm_goto_with_outputs)]` in the pinned Rust version.

```rust,ignore
use core::arch::asm;

pub fn increment(mut value: u16) -> u16 {
    unsafe {
        asm!("addd #1", inout("d") value, options(nomem, nostack));
    }
    value
}
```

## Registers and operands

| Register class | Values | Hardware allocation |
|---|---|---|
| `reg` | `i8`/`u8`, `i16`/`u16`, 16-bit pointers | A/B for bytes; available index registers for words/pointers |
| `reg_byte` | `i8`/`u8` | A/B |
| `reg_data` | `i16`/`u16`, 16-bit pointers | D |
| `reg_addr` | `i16`/`u16`, 16-bit pointers | Available index registers |

Explicit `"a"`, `"b"`, `"d"`, `"x"` and `"y"` operands accept their matching
widths; `isize` and `usize` are 16-bit values. Uppercase spellings are aliases.
Y is unavailable as an explicit
operand on OS-9, where it can be the frame pointer. U is reserved for the
frame pointer or OS-9 data base; generic allocation may select U when the
backend proves it available. S/SP, PC and DP are forbidden as explicit
operands. A temporary change to reserved state must be restored inside the
assembly block, including on every outgoing label edge.

The compiler checks that D overlaps A and B, while A and B remain independent.
Conflicting inputs or outputs are rejected. A late output may reuse a consumed
input; an early output must not. All standard `in`, `out`, `lateout`, `inout`
and `inlateout` forms use Rust's normal rules, including split input/output
expressions and discarded outputs. Constants and function/static symbols use
`const` and `sym`. There are no MC6809-specific template modifiers; labels and
symbols receive LLVM's required internal formatting automatically.

`out("cc") _` declares a condition-code clobber. The four LLVM direct-page word
registers RS0–RS3 are also clobber-only. Their internal `reg_clobber` class has
no value types and cannot be used for generic allocation or typed operands.
Use ABI clobbers for native calls rather than naming compiler scratch storage.

## Calls, flags and memory

`clobber_abi("C")` and `clobber_abi("system")` follow the compiler's C calling
convention: A, B, X and RS0–RS3 are volatile; Y/U are preserved. Separate A/B
clobbers ensure an explicit A output does not accidentally preserve B. This
is the ordinary function ABI, not the OS-9 kernel syscall convention.

```rust,ignore
// `callee` has an extern "C" fn(u16) -> u16 signature on this target.
unsafe {
    asm!("lbsr {target}", target = sym callee,
         inlateout("x") value, clobber_abi("C"));
}
```

Flags and memory are conservatively clobbered by default. `preserves_flags`,
`nomem`, `readonly`, `nostack`, `pure`, `noreturn` and `raw` use Rust's standard
contracts and validation. For example, ADD changes flags and must not claim
`preserves_flags`. Calling another function must account for its register,
stack and memory effects. The compiler does not prove that assembly text
honors these unsafe promises.

## Control flow and other macros

Rust `label { ... }` operands lower to GlobalISel `INLINEASM_BR` instructions.
Outputs are captured on the fallthrough edge and on indirect edges, including
multiple outputs and merged control flow. `global_asm!` and `naked_asm!` use the
same assembler; naked functions must implement their declared ABI themselves.
Use constants or symbols rather than register operands in those two macros,
as required by Rust.

This contract targets the base 6809 ISA. HD6309 extension registers, floating
or SIMD register operands, foreign assembly dialects and exception unwinding
are outside this target's contract. The target uses panic abort. Existing
interrupt and firmware drivers retain their external `.S` implementations;
this change does not migrate their timing or stack conventions.

## Validation

After rebuilding the compiler and target sysroots, run:

```sh
XROAR="$PWD/.tools/xroar-input/bin/xroar" \
  python3 tools/test_inline_asm.py --execute --output build/inline-asm-contract
```

The gate compiles all three target triples at O0/O1/O2/O3/Os/Oz and reassembles
the output. It checks register, type, alias, modifier and option diagnostics;
verifies LLVM IR flag/memory/clobber contracts; and runs the same
runtime-selected witnesses against independent host and Python oracles on ROM,
HDB-DOS, NitrOS-9 Level I and Level II at O0/O2. Separate LLVM cases exercise
asm-goto outputs, shared/duplicate destinations and loops with the machine
verifier enabled. The generated summary records compiler-driver and LLVM
hashes; logs and binaries remain beside it. Passing this gate establishes its
listed cases, rather than proving every possible assembly template correct.
Independent execution groups run two at a time by default; use `--jobs 1` for
serial groups. Every run owns its disks and debugger connection.

The [2026-12-23 qualification record](../tests/inline_asm/qualification-2026-12-23.json)
contains 18 passing Rust builds, 73 rejection checks, 12 LLVM builds covering
eight control-flow cases each, and 1,008 verified target executions. The existing
bitmap blitter also passes 398 cases / 796 Rust and assembly calls. The backend
regression suite passes and both patch generators reproduce identical patches.
The asm-goto regression includes the O2 PHI-constant placement failure found
during execution testing.

Rebuild the ordinary `std` sysroots after changing the compiler, so cached
libraries match its metadata. The same record includes successful DECB and
OS-9 compile/link checks of `std::arch::asm!` (those two smoke binaries were
not executed):

```sh
python3 tools/build_std.py --platform decb
python3 tools/build_std.py --platform os9
python3 tools/rustc_std.py tests/inline_asm/std.rs --output build/asm-std-decb
python3 tools/rustc_std.py tests/inline_asm/std.rs \
  --sysroot build/std-os9/sysroot --output build/asm-std-os9
```
