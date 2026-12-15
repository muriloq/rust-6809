# Binary stdin and the std API inventory

## Input semantics

OS-9 `std::io::stdin()` preserves redirected file bytes. Only a terminal
(`IsTerminal` / the kernel device-status query) maps CoCo Enter, CR, to the Rust
text newline LF. Disk BASIC stdin is its interactive BASIC console; this does
not add DOS file redirection or pipe support. `File::read` remains binary.

The one-byte shared pending buffer is preserved across `Stdin`, `&Stdin` and
`StdinLock`. Empty reads neither consume input nor acquire a second lock.
A redirected file containing `A\r\nB\rC\nD\r` produces three `read_line`
results: `A\r\n`, `B\rC\n`, `D\r`, followed by EOF. A CR inside a file is not
an interactive Enter key.

Run the focused execution gate after building both std sysroots:

```sh
python3 tools/test_stdin.py --output build/stdin-check --jobs 4
```

Use a fresh output directory. This command prepares the existing optional input
XRoar, then exercises:

- All 256 byte values, leading CR/LF/NUL/FF, peeking, mixed locks, empty reads and
  EOF through the same Rust body on the host and OS-9.
- Exact redirected line contents and byte counts, including embedded CR and
  trailing CR without LF.
- Real kernel console input `A`, Enter, `Z`. The adapter opens `/term` for the
  child and injects physical key events through XRoar; bytes are read through
  std. It requires the complete ordered keyboard protocol and guest completion.
- All five supported OS-9 profiles at O0/O2, including CoCo 1/2 Level I with the
  existing 32 KiB process footprint limit, a 2 KiB stack reservation and no
  extra process-memory request.
- The earlier Level I exact-read regression, OS-9 redirected text lines and
  Disk BASIC/HDB-DOS terminal text behavior.
- A private link-time mutation forcing a redirected file to report terminal
  status. All four binary-case configurations must finish with panic 101;
  compilation failure, timeout and missing completion do not count as detection.

The old `stdin_exact_l1` expected LF for a CR file byte. Its expectation now
requires the original CR, and its host adapter receives binary input unchanged.
The OS-9 `input_lines` text fixture now contains LF; its expected line is
unchanged. The BASIC terminal fixture retains CR. The new line test explicitly
checks CR preservation rather than hiding it by changing all fixtures to LF.

## Generate an inventory of the actual std libraries

```sh
python3 tools/build_std.py --platform decb
python3 tools/build_std.py --platform os9
python3 tools/std_api_inventory.py --output build/std-api-check --jobs 4
```

Requires the repository's pinned compiler build and its development metadata,
which `tools/build.py` supplies. No installed host Rust version is substituted.
The inspection driver is compiled against that exact rustc revision. Existing
sysroots must match their recorded runtime/build sources; stale builds fail.

The output directory contains:

- `inventory.md`: root modules and classification counts.
- `inventory.csv` and `inventory.json`: public paths, namespace, classification,
  reasons, source/reference kinds and experimental-API indication.
- `decb-exports.jsonl` and `os9-exports.jsonl`: compiler-resolved exports,
  reexports, public fields, type-alias members (including primitive/slice aliases), inherent methods, trait items and
  enum variants, with canonical
  definitions, compiler signature text, stability and source locations.
- Parsed reference declarations from the pinned upstream Rust std source,
  unresolved reexports, unexpanded macro sites and compiler logs.
- Nineteen compile probes per target (including typed signature contracts),
  saved diagnostics and exact commands.
- A real-compiler fixture covering private-module public aliases, methods,
  anonymous trait return types, fields, aliases, hidden variants, macros, cfg,
  cfg_attr and cyclic reexports. Privately altered return types, generic
  bounds and const qualifiers must trigger the metadata comparison.
- Toolchain pins, compiler/LLVM/library hashes, source hashes and reviewed-policy
  hashes for reproducibility.

Actual exports are obtained from rustc metadata. Reference declarations are
parsed by the Rust frontend, including attributes and use trees. This is not a
Rust source parser implemented in Python. Types, values and macros have distinct
namespaces: the presence of `env!` does not establish `std::env` services.
Classification counts refer to path/namespace pairs; one spelling can have
several rows.

The classifications deliberately separate evidence:

| Status | Meaning |
|---|---|
| `DECLARED` | Compiler-resolved public item, without a runtime correctness claim |
| `PARTIAL` / `PLATFORM_LIMITED` | Reviewed runtime restrictions |
| `UNSUPPORTED` | Export exists, but the reviewed operation rejects requests |
| `PARTIAL_BACKEND` | Backend support has explicit restrictions |
| `NOT_EXPORTED` | Explicit reference declaration absent from that target namespace |
| `TARGET_NOT_APPLICABLE` | All known rustc-parsed cfg branches exclude this target |
| `CONDITIONAL_NOT_EXPORTED` | Applicability depends on unknown library features/build flags |
| `UNRESOLVED_REFERENCE` | Source reexport needs further expansion/resolution |

Semantic restrictions live in `tools/api/semantics.json`, separate from automatic
availability detection. Each rule has a source SHA-256; a changed implementation
requires reviewing the annotation. For example, `std::io::pipe` is exported but
returns `Unsupported`; it is never counted as a working pipe implementation.

The inventory compares actual metadata against a reviewed public-API baseline.
Names, namespaces, function/field types, const/async qualifiers and inherited generic clauses contribute
to the fingerprints; source spans do not. Removing an export or changing its
signature/bounds fails CI. Additions are reported without failing the gate.
The baseline is compiler-specific. To review changes:

```sh
python3 tools/std_api_inventory.py --output build/api-review --baseline tools/api/baseline.json
```

After reviewing intentional changes and their tests, write a new baseline with
`--write-baseline tools/api/baseline.json`. This is an explicit maintenance
operation; CI never updates it automatically. The report retains the comparison
and the new `api-snapshot.json`.

The report also compares whitespace-normalized source signature spelling where
both source declarations resolve. `SOURCE_TEXT_MATCH` and
`SOURCE_TEXT_DIFFERENCE_REVIEW` are syntax results, not proofs of type equivalence:
parameter names, aliases and equivalent bounds can differ. Typed compiler probes
provide additional focused type checks against selected upstream interfaces.

Target cfg expressions are serialized from the Rust AST and evaluated with three
values: true, false or unknown. Target flags and known test/doc flags are resolved;
custom standard-library features remain unknown. Ordinary cfg_attr changes to
stability/docs do not incorrectly hide the whole API. Explicit chains of use/type
aliases are resolved; source macros are still recorded when unexpanded.

This remains a conservative std inventory. Complete macro expansion, primitive
inherent methods and trait implementation conformance are not provided. Generic
alias members retain their defining-item metadata signatures; the alias type
itself is fingerprinted as well. Fields of hidden variants stay hidden. Paths
involving complex `#[path]` mappings or qualified types may remain unresolved.
Reference reexports from core/alloc use the compiled target libraries, so this
comparison is not an independent upstream core/alloc conformance test. There is
no std-completeness percentage. Metadata/type checks do not prove correct 6809
execution or fit in RAM.

Runtime evidence is separate from declaration status. With
`--execution-evidence <contracts-run>/execution-evidence.json`, the inventory
adds `VERIFIED_BOUNDED_CASES` and the test IDs from audited execution results.
Source, result-summary and audit hashes must still match. This records specific
observations, not complete behavioral validation of an API or every trait impl.

The stdin, behavioral-contract and inventory gates run in `tools/ci.py smoke` and `full` after std builds. The normal
smoke command, including earlier correctness gates, is:

```sh
python3 tools/ci.py smoke --output build/smoke-check --jobs 4
```

The [2026-12-14 evidence summary](../tests/results/stdin-api-2026-12-14.json)
records the 22-stage smoke pass, 44 verified stdin configurations, four detected
CR-corruption mutations, 24 API compile probes and source/report hashes.
Executions used XRoar; this is not physical CoCo qualification.

For an unchanged core campaign, CI accepts the explicit
`--reuse-unified-core <previous-PASS-run>/unified-core` option. It reruns the core
artifact/source/vector/LLVM audit and marks `execution_reused` with the original
execution directory; it does not relabel old execution as a fresh emulator run.
The default command executes the whole core matrix. This increment retained the
first smoke run (including its failed service time-budget cases), then used this
option while rerunning the changed service contracts and all other smoke gates.

The [2026-12-15 expansion qualification](../tests/results/std-expansion-2026-12-15.json)
records 120 new verified configurations, 38 API probes, zero baseline regressions,
the real return-type/bound/const mutation checks and four detected native-runtime
mutations. The 23-stage smoke result explicitly records reuse and reauditing of
the unchanged 556-vector core execution.
