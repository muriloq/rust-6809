# f64 parsing with an ordinary std entry on a 64 KiB CoCo

`float_parse64_std_l1` executes on **NitrOS-9 Level 1, CoCo 1/2, original 6809,
64 KiB**, at application O0 and O2. It has an ordinary Rust `fn main()`, uses
`std::io::stdin/stdout/stderr`, and retains the CoCo std fork's default panic
handler. It does not declare `no_std`, `no_main` or a private panic handler.
The earlier freestanding `float_parse64_l1` remains a separate regression.

## Reproduce

```sh
python3 tools/build_std.py --platform os9
python3 tools/l1_std_cases.py
python3 tools/test_std_os9.py --manifest tests/std/os9_l1.json --profile nitros9-l1 --cases float_parse64_std_l1 stdin_exact_l1 --output build/f64-std-new --jobs 2
python3 tools/report_l1_std.py build/f64-std-new --output build/f64-std-new-report.json
```

Use a fresh output directory. The complete available smoke gate is:

```sh
python3 tools/ci.py smoke --output build/f64-std-smoke-new --jobs 3
```

The packaged module is under
`build/f64-std-new/nitros9-l1/float_parse64_std_l1/O0/test.os9` (and `O2`).
Generated application assembly, LLVM IR, map and build settings are in each
case's `package/` directory. The separately compiled Rust adapter's assembly,
IR and library are under `adapters/os9/l1_float_std_transport/`.

## What changed

- The default panic hook uses a small formatting sink that discards the final
  I/O error. It preserves the exact `PanicInfo` display text and calls **std
  `write_all`**, retaining interrupted-I/O retries and short-write handling.
  It avoids carrying an `Option<io::Error>` through the generic formatting
  adapter's character path. Panic hooks, allocation failure reporting and
  source locations remain supported; no unwinding was added.
- `Stdin::read_exact` and `Read for &Stdin` acquire their existing input lock
  once per nonempty exact read. The upstream locked-reader implementation still
  handles retries and EOF. Empty exact reads return without borrowing the state.
- The std test borrows the three small special-input arrays instead of moving
  their ownership/drop state through O0 code. The bit-vector loop uses a bounded
  index. **All 21 original strings/IEEE bit expectations and 15 special-input
  checks are unchanged**, including the 803-character string. The Rust core
  parser and arithmetic helpers were not replaced or altered.
- The I/O/result adapter is a separate Rust crate built at Oz, just as native
  adapters are compiled separately. The host uses the same adapter source.
  **O0 numerical application functions remain O0 with LLVM `optnone` and
  `noinline`**, checked by the execution auditor. This is not a whole-program
  switch from O0 to Oz. The driver now accepts `--extern NAME=PATH` for genuine
  separately compiled Rust crates; library sources, compiler, flags, archives
  and snapshots are audited.
- The existing `os9-l1-64k` profile disables unnecessary eager native data-area
  growth in the **supervisor as well as the child**. The old supervisor asked
  to grow toward 4 KiB while waiting for the child. This caused `F$Fork` memory
  failure or prevented the child from writing its final locations file. The
  supervisor keeps its native 128-byte heap and 2 KiB stack. Defaults outside
  this named profile remain unchanged. No assembler, loader or module-format
  redesign was needed.
- The std f64 case reserves 2,560 bytes of stack, with an actual observed main
  peak below that reservation. The original core case keeps its 3,072 bytes.

A pass still requires the supervisor's real completion/exit packet, expected
output, and successful final process-base/DP/stack-restoration checks. Printing
PASS followed by a result-file allocation failure does **not** pass.

## Verified sizes and memory scope

The [execution report](../tests/results/os9-l1-f64-std-2026-12-14.json) records
the complete 32-configuration Level 1 suite, including the std f64 case:

| Application mode | Module | Declared process data | Page-rounded subtotal |
| --- | ---: | ---: | ---: |
| O0 | 28,552 B | 3,310 B | 32,000 B |
| O2 | 27,702 B | 3,262 B | 31,232 B |

The subtotal includes reserved stack but excludes OS, shell, supervisor and
kernel buffers; the profile ceiling is 32,768 B. Successful 64 KiB execution
establishes fit for these cases. The earlier minimal std experiment occupied
33,536 B rounded at O0 and failed the budget. Its scaffolding and stack policy
were different, so that is not an isolated compiler code-size comparison.

For a controlled comparison, the [size report](../tests/results/os9-l1-f64-std-size-2026-12-14.json)
compiles identical final source, adapter, stack reservation, flags and C wrapper
against pre-change and post-change std/runtime sysroots:

| Mode | Before module / data | After module / data |
| --- | ---: | ---: |
| O0 | 28,894 / 3,322 B | 28,552 / 3,310 B |
| O2 | 28,008 / 3,274 B | 27,702 / 3,262 B |

Thus the runtime change alone saves 342 B of module at O0 and 306 B at O2,
plus 12 B of data in each. That comparison is **compile/size evidence only**.
The adapter, harness and supervisor changes are additional contributions.
Reproduce it with `tools/compare_std_f64_size.py --baseline-sysroot OLD --sysroot
NEW --output FRESH_DIRECTORY`, preserving the old sysroot before rebuilding.

[Stack/page JSON](../tests/results/os9-l1-f64-std-memory-2026-12-14.json) and
[CSV](../tests/results/os9-l1-f64-std-memory-2026-12-14.csv) report the separate
instrumented measurement:

| Mode | Peak main stack | Reserved stack | Minimum free physical RAM during main |
| --- | ---: | ---: | ---: |
| O0 | 2,142 B | 2,560 B | 1,280 B |
| O2 | 1,962 B | 2,560 B | 2,304 B |

These are the main call/return interval, excluding CRT, wrapper, kernel and IRQ
frames from the stack count. Free physical pages include system allocations in
that interval; they are not whole-boot minima. Instrumented binaries include
marker code/data, so their free-page margins describe those binaries.
**Heap is not measured in this campaign**: `--stack-only` avoids linking an
otherwise unused 512-byte arena plus its telemetry. Heap fields are explicitly
null, not claims of zero heap use. Controls still verify known instruction
cycles, unwritten stack reservation, code filtering and transient page changes.

```sh
python3 tools/setup_stack_profiler.py
python3 tools/profile_std_memory.py --stack-only --manifest tests/std/os9_l1.json --profile nitros9-l1 --cases float_parse64_std_l1 --output build/f64-std-memory-new
python3 tools/report_std_memory.py build/f64-std-memory-new --output build/f64-std-memory-new-report.json
```

## Failure oracles and compatibility

The std adapter reports mismatches as ASCII `F64!` followed by four hexadecimal
index digits, sixteen actual-bit digits and sixteen expected-bit digits. This
preserves every bit through the console's LF-to-CR conversion. The separate
expected-panic test uses index 10 and a value with byte `$0a` to guard against
binary result corruption. It requires the full expected packet and default
panic report, with exit 101; it is not mixed into the defined-result manifest.

```sh
python3 tools/test_std_os9.py --manifest tests/std/os9_l1_panic.json --profile nitros9-l1 --output build/f64-std-diagnostic-new
python3 tools/mutate_l1_f64.py --case float_parse64_std_l1 --output build/f64-std-mutation-new
```

The mutation replaces only a private native f64 sign helper, XORing `$81`
instead of `$80`. The unchanged host passes; the target rejects vector 1,
actual `$8100000000000000`, expected `$8000000000000000`, with verified panic
completion. [Mutation report](../tests/results/os9-l1-f64-std-mutation-2026-12-14.json).

Four host Rust controls exercise interrupted/short writes with UTF-8, zero
writes, permanent I/O errors and formatter errors. Additional O0/O2 execution
campaigns verify default panic, formatted/custom hooks, OOM/default hooks and
line input on [Disk BASIC](../tests/results/os9-l1-f64-std-panic-decb-2026-12-14.json)
and [OS-9](../tests/results/os9-l1-f64-std-panic-os9-2026-12-14.json).
The [complete smoke](../tests/results/os9-l1-f64-std-smoke-2026-12-14.json) passes
all **17 stages**, including 184 Python tests (one runs the four Rust formatting
controls), 16 runtime arena tests, HDB-DOS and all four supported CoCo 3 OS-9
profiles. The new stack-only mode also passes the independent
[known-frame workload](../tests/results/os9-l1-f64-std-stack-control-2026-12-14.json).

Physical CoCo + mini IDE validation remains pending. A passing bounded std
application does not establish that arbitrary applications or all std APIs fit
in 64 KiB. Float-to-text formatting is not qualified by this parser case.
