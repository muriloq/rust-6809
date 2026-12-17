# OS-9 aligned frames and inlined arena

The reproduced aligned-frame register-allocation failure is fixed in the LLVM
backend. OS-9 keeps U as the process data base; stack realignment reserves Y.
Only X remains available in INDEX16. A folded pointer-memory comparison used
two INDEX16 inputs simultaneously: its value and its memory address. No amount
of spilling could satisfy that instruction's constraint.

The existing single-index pre-allocation pass now moves the comparison value
into ACC16 (D/the word register bank), retains the address in X and selects the
16-bit comparison with the same predicate and memory operands. Both branch and
value-producing comparison pseudos are handled. The rewrite is restricted to
OS-9 realigned frames and register-addressed memory operands. Pointer width,
calling convention, frame alignment and register preservation are unchanged.
The reproducible implementation is in `tools/patch_llvm.py` and the generated
`patches/llvm-mc6809-rust.patch`.

The later [consolidated no_std qualification](no-std-qualification.md) also
covers an O0 register-operand variant and an independent same-destination
branch-relaxation bug found by combination tests. Their permanent IR/MIR
regressions supplement this original memory-operand fix.

## Permanent regressions

- `tests/compiler/os9-aligned-loaded-compare.ll` is a small, fully defined
  code-generation reproduction: runtime pointer arguments and an aligned frame
  with a volatile runtime witness. `tools/test_backend.py` compiles six unsigned
  pointer predicates at O0/O2 with LLVM's machine verifier.
- `tests/cases/abi_os9_aligned_compare.rs` executes both equality outcomes.
  `abi_os9_aligned_order.rs` checks all six comparison results. Pointer operands
  refer to valid elements of the same array. Inputs and literal expected results
  are in `tests/os9_aligned_frames.json`; the host runs the same Rust bodies.
- `abi_os9_inlined_arena` reuses the original `library_arena.rs` body. OS-9
  `Arena::allocate/deallocate` now permit inlining. The gate checks the actual
  O2 IR for an aligned frame and absence of allocation/deallocation calls.
  GlobalAlloc adapter call boundaries and the DECB call policy remain unchanged.
- Existing aligned-frame, outgoing-argument, register-pressure, arena, alloc
  and Box regressions run with their existing inputs and expected outputs.

## Reproduce

After the normal pinned toolchain build, run:

```sh
python3 tools/test_os9_aligned_frames.py --output build/aligned-frames-check
```

Use a fresh output directory. The command checks unit tests, patch reconstruction
and idempotence, backend code generation, host results and XRoar execution at
O0/O2 on NitrOS-9 I/II, plus the new cases on HDB-DOS. Existing firmware/tool
setup is required. Each stage retains diagnostics; execution folders contain
Rust source, vectors, generated IR/assembly, linker maps and runner artifacts.

For a pre-fix LLVM snapshot with its matching shared library, add
`--before-llc /path/to/before/bin/llc`. This negative control requires the old
backend to fail with the register-allocation diagnostic for both the minimal
fixture and the newly generated inlined arena. It does not alter the patched
compiler or accept incorrect results.

The [qualification record](../tests/results/os9-aligned-frames-2026-12-15.json)
records **42 configurations and 322 verified target executions**, all passing,
plus 221 unit tests and 12 minimal LLVM predicate/optimization probes. Both
pre-fix negative controls failed with the expected register-allocation error.
The record includes the executed scope and compiler hashes. The original failure remains in
`build/arena-regressions/os9/library_arena/O2`; the focused campaign is retained
under `build/os9-aligned-qualified`.

This resolves the reproduced compiler bug. It does not establish unrestricted
Rust layouts/inlining, complete core/std support or physical-machine validation.
