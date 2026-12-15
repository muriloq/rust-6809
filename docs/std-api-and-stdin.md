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
  reexports, inherent methods, trait items and enum variants, with canonical
  definitions, compiler signature text, stability and source locations.
- Parsed reference declarations from the pinned upstream Rust std source,
  unresolved reexports, unexpanded macro sites and compiler logs.
- Twelve compile probes per target, saved diagnostics and exact commands.
- A real-compiler fixture covering private-module public aliases, methods,
  anonymous trait return types, macros, cfg, cfg_attr and cyclic reexports.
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
| `CONDITIONAL_NOT_EXPORTED` | Absent declaration has a cfg gate; applicability remains unresolved |
| `UNRESOLVED_REFERENCE` | Source reexport needs further expansion/resolution |

Semantic restrictions live in `tools/api/semantics.json`, separate from automatic
availability detection. Each rule has a source SHA-256; a changed implementation
requires reviewing the annotation. For example, `std::io::pipe` is exported but
returns `Unsupported`; it is never counted as a working pipe implementation.

This is a conservative API inventory, not a full std conformance result.
Reference cfg/macro expansion, public fields, complete trait implementation
coverage, primitive/aliased inherent methods and signature equivalence remain
outside the comparison.
Source paths affected by `#[path]` or complex reexports can remain unresolved.
Compiler signature text is retained for inspection, not treated as proof of
signature compatibility. There is no percentage claiming std completeness.
Successful metadata probes establish name/type availability, not linking,
6809 instruction generation, memory fit or correct execution.

Both gates run in `tools/ci.py smoke` and `full` after std builds. The normal
smoke command, including earlier correctness gates, is:

```sh
python3 tools/ci.py smoke --output build/smoke-check --jobs 4
```

The [2026-12-14 evidence summary](../tests/results/stdin-api-2026-12-14.json)
records the 22-stage smoke pass, 44 verified stdin configurations, four detected
CR-corruption mutations, 24 API compile probes and source/report hashes.
Executions used XRoar; this is not physical CoCo qualification.
