# Console optimization qualification, 2026-12-24

Three library changes are implemented and measured in the console viewer:

- `NativeVdgRenderer::fill` translates the glyph and inverse state once, then
  fills the 512 physical bytes. Cursor removal and volatile writes are retained.
- `VideoMemory::surface` can retain canonical SG validation. `MemoryBuffer`
  keeps one flag; `DoubleBuffer` keeps one per physical page. Presentation
  retains both flags. `memory_mut`, `pages`, and `ValidatedSurface::into_raw`
  invalidate the affected allocation before raw access. Other video backends
  default to validating every borrow.
- Canonical extended-SG recoloring uses four occupancy entries instead of a
  256-byte table. Arbitrary raw bytes use a separate nibble transform with the
  original result for every byte. The canonical loop has no per-byte fallback
  test. SG4 and PMODE palette behavior is unchanged.

`RasterRenderer` uses retained borrows for borders and recoloring. Its native
row and glyph kernels preserve canonical encoding through the unsafe
`canonical_memory_mut` contract. Ordinary `Surface` layout is unchanged; the
separate `ValidatedSurface` contains the optional validation flag reference.
It permits typed mutations and read-only dereferencing without exposing a
mutable `Surface` that could escape to raw access unnoticed. The existing free
function `coco_video::surface` retains its original return type and validation.
Existing `TextRenderer` and `BitmapRenderer` pixel paths have not been migrated
to the cached interface.

## Matched application measurements

All ten menu options passed. **449 update intervals** matched by option, font
size and event, with every update checked against the independent pixel oracle.
All **28 final framebuffer snapshots** also matched the baseline byte for byte.
Intervals include the complete update and presentation, including VSYNC
waiting; BASIC loading and idle input waits are excluded.

| Mode | Matched updates | Fewer update cycles | Linked payload delta |
|---|---:|---:|---:|
| Native VDG | 23 | 38.325% | +150 bytes |
| PMODE 4 | 187 | 0.015% | +118 bytes |
| PMODE 2 | 22 | 0.293% | +114 bytes |
| PMODE 3 | 65 | <0.001% | +130 bytes |
| SG8 | 60 | 13.780% | +510 bytes |
| SG12 | 46 | 18.186% | +488 bytes |
| SG24 | 46 | 7.987% | +492 bytes |

The cycle-weighted reduction across this event mix is **2.432%**. This is a
speed/stack tradeoff: all linked viewer variants grew. Small PMODE differences
do not establish a useful PMODE speedup. Both builds use the same compiler;
no LLVM optimization is credited. These results do not measure all applications
or the additional candidates concerning glyph arithmetic, packets, UTF-8
traversal, row copies and geometry.

An earlier four-entry kernel that tested canonical encoding on every byte
regressed SG performance and was rejected. Its artifacts remain in `stage1`,
`stage3`, and `after`; **`selected` is the qualified build**.

## Memory and validation

The viewer's `.data` remains 65 bytes and `.bss` 6,146 bytes in all seven mode
builds. Framebuffer and font/cache reservations are unchanged, with no heap.
Owner flags and borrowed-surface metadata live in stack objects. Target
disassembly shows the SG24 `WindowDisplay::theme` local reservation falling
from **275 to 32 bytes**, while `coco_viewer_main` rises from 600 to 607 bytes.
These are local reservations, **not measured whole-program peak stack bounds**.
Every replay passes the font/cache stack guard and confirms drawing leaves
the visible page intact until presentation.

Host tests cover all 1,024 native glyph/inverse/reverse combinations against
individual-cell drawing, all 4,096 raw SG byte/color/inversion combinations,
and invalidation after direct raw mutation and `into_raw`. Complete console,
video and graphics host suites pass. Native tests pass **112 remap vectors**
(both kernels, empty/singleton spans, arbitrary bytes, canonical pairs, all inks,
inversion, ABI and buffer guards) and **1,656 glyph vectors** covering paths
that preserve cached validation. The `final` and `selected` disks are
byte-identical, binding native-kernel results to the selected artifact.

A current normal PM3 Orbital build also links at 45,069 loaded bytes, under its
45,312-byte limit. This is a build check only; this campaign does not qualify
a new Orbital release or replace its earlier distributed disks.

## Evidence and reproduction

Artifacts: `build/console-opt-20261224`. `comparison.json` records matched
events, cycles, loaded sizes, disk hashes and current source hashes. Original
and rejected builds remain available. Qualified disk:
`selected/console-viewer.dsk`.

```sh
python3 tools/build_console_viewer.py --output build/console-opt-20261224/selected --jobs 3
python3 tools/test_console_viewer.py --build build/console-opt-20261224/selected --output build/console-opt-20261224/verify-selected
python3 tools/test_console_sg_remap.py --build build/console-opt-20261224/selected --output build/console-opt-20261224/native-selected
python3 tools/test_console_glyph_kernel.py --build build/console-opt-20261224/selected --output build/console-opt-20261224/glyph-selected
python3 tools/report_console_optimizations.py --root build/console-opt-20261224
```

Use fresh output paths when rebuilding; existing directories intentionally
preserve qualification evidence. Comparison requires preserved baseline
replays in `verify-before` and `verify-before-rest`.
