# Compact regression programs for a 64 KiB CoCo

The reduced cases execute on **NitrOS-9 Level 1, CoCo 1/2, original 6809,
64 KiB RAM**, at application O0 and O2. They reuse the existing OS-9 module,
disk image, supervisor, exit-status and result-collection pipeline.

```sh
python3 tools/build_std.py --platform os9
python3 tools/l1_std_cases.py
python3 tools/test_std_os9.py --manifest tests/std/os9_l1.json --profile nitros9-l1 --output build/l1-small --jobs 4
python3 tools/report_l1_std.py build/l1-small --output build/l1-small-report.json
```

Use a fresh output directory. `tools/ci.py smoke` and the full qualification
command also include the small Level 1 suite.

The follow-up [bounded profile and file utility](os9-l1-profile-and-tools.md)
extends this initial qualification to fourteen IDs / 28 configurations and
measures actual Level 1 stack, Rust heap and free physical pages.

## What was reduced

The full [f64 corpus](../tests/std/float_parse_boundaries64.rs) and
[large combined cases](../tests/std/generated/combo_seed_1.rs) remain unchanged
and enabled on the larger profiles. The compact cases have separate IDs and
declare their narrower coverage in [os9_l1.json](../tests/std/os9_l1.json).

* `float_parse64_l1` retains **all 21 original decimal strings and exact IEEE
  expected bit patterns**, including the 803-character input, subnormals,
  overflow and rounding ties. It also retains the original four NaN, three
  infinity and eight invalid-input checks. It calls the same Rust `core`
  parser. Its target uses `no_std` with a small C-entry/read/write/panic adapter;
  the numerical test body is identical on host and target. The existing native
  byte-based comparison/sign helpers avoid loading FPO9. This case qualifies
  the core parser, not Rust std console formatting.
* `combo_btree_file_l1` combines a four-element u16 array, `BTreeMap`, a
  non-inlined arithmetic call and real file writes/reads.
* `combo_hash_file_l1` combines `Vec<u16>`, `HashMap`, a small explicit hasher,
  the same call and file workload. The default hasher, Rc/RefCell, formatting,
  larger arrays and both maps together remain covered by the original tests.

Each combination has runtime inputs **48, 75 and 90**. It starts with boundary
values including `$00ff`, `$ffff` and `$8000`, computes wrapping results, keeps
values live across file calls, and verifies **every byte of a 33-byte file**
against independent Python literal expectations. The runner additionally reads
the actual disk file and compares its exact length/content. These are smaller
workloads, not shortened expectations for the original 257-byte cases.

`tools/l1_std_cases.py --generate` regenerates the bounded combination fixtures
and manifest. Unit tests anchor a complete known output and verify that no f64
vector or special-input expectation was dropped.

## Memory policy

The default std driver still reserves a 6 KiB stack and asks the native CRT to
grow the process data area toward 8 KiB. The compact manifest explicitly uses:

| Case | Reserved stack | Eager native data-area growth request |
| --- | ---: | ---: |
| f64 core parser | 3,072 bytes | 0 |
| [f64 with ordinary std entry](os9-l1-f64-std.md) | 2,560 bytes | 0 |
| Combined collections/files (current) | 1,536 bytes | 0 |

Zero disables the **eager growth request**, not the Rust allocator. The
collection cases retain the ordinary **512-byte Rust arena**. The runtime's
header allocation, native kernel services and any actual allocator request
still obey OS-9's physical memory limits.

The unused eager expansion was significant on Level 1: a program could load,
then consume the remaining free pages before the filesystem obtained its
buffers, causing `ENOMEM` during file I/O. Merely checking F$Fork, shrinking the
stack or adding a C pool did not establish success. Qualification requires the
original completion, output, file, process-base/DP and stack-restoration checks.
No loader, assembler, executable format or machine RAM limit was changed.

The linker driver exposes `--os9-stack-bytes`,
`--os9-memory-request-bytes` and `--freestanding` for these explicit adapters.
The auditor checks the requested flags, actual linked `.stack` size, generated
module CRC, O0 `optnone` on the test body, frozen Rust adapter modules, and
XRoar's actual `-ram 64 -machine-cpu 6809` invocation.

## Initial verified result (before the expanded suite)

**14/14 host and 14/14 target executions passed**: two f64 configurations and
twelve combination configurations. A successful-exit/missing-output negative
control was rejected. [The audited report](../tests/results/os9-l1-compact-2026-12-14.json)
includes source hashes, build settings and raw artifact locations.

| Compact program | O0 module | O2 module | Header data O0 / O2 |
| --- | ---: | ---: | ---: |
| f64 | 25,308 B | 19,890 B | 3,668 / 3,404 B |
| BTreeMap + array + file | 26,914 B | 18,921 B | 4,240 / 3,760 B |
| HashMap + Vec + file | 26,296 B | 20,891 B | 3,984 / 3,744 B |

These initial numbers used a 2,560-byte collection stack reservation. The
largest rounded module-plus-declared-data subtotal was **31,488 bytes**.
Header data includes the reserved stack; this subtotal excludes the kernel,
shell, supervisor and kernel filesystem buffers. Actual completion on the
64 KiB machine is the fit criterion. No physical hardware run is claimed.

The final smoke passed 170 Python unit tests, 16 host runtime tests, all fourteen
Level 1 configurations and the existing Disk BASIC/HDB-DOS/four CoCo 3 profile
smoke cases. The two original large workloads were additionally re-executed at
O0/O2 on Level 2 and passed unchanged.

An independent [native-helper mutation](../tests/results/os9-l1-f64-mutation-2026-12-14.json)
changed only f64 sign handling in a private assembly object. The compact parser
rejected vector 1 (`-0`): actual `$8100000000000000`, expected
`$8000000000000000`. Host execution passed; the CoCo completed with assertion
exit 101. This negative control is separate from the fourteen passing cases.

```sh
python3 tools/mutate_l1_f64.py --output build/l1-negative-control
```
