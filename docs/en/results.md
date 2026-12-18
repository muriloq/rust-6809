[Português](../pt-BR/results.md) · [English](../en/results.md)

# Recorded verification

These results describe the emulator campaign retained under `build/`. Re-run validation when sources change. They are not physical-hardware certification.

| Check | Result |
|---|---|
| Python | PASS: 283 |
| Runtime / all features | PASS: 29 |
| Console / fonts | PASS: 26 |
| Console / default | PASS: 19 |
| Graphics / embedded-graphics | PASS: 10 |
| Rustdoc / run + compile-fail | PASS: 3 + 1 |
| Console / configurations + executions | PASS: 80 + 147 |
| ASM kernels / configurations + executions | PASS: 3 + 6 |
| Rust examples / builds + executions | PASS: 19 + 19 |
| Viewers / 32, 40, 51 columns | PASS: 3 |

The console matrix covers Disk BASIC, HDB-DOS IDE and five OS-9 profiles: NitrOS-9 Level 1/2, Tandy Level 2, Level 2 beta and windowing. Bitmap/SG renderers are also tested in RAM; those results do not imply presentation support for extended SG on a CoCo 3. Dedicated presentation tests use private NitrOS-9 VDG boots: native text plus all nine physical modes on Level 1, and native text, SG4 and PMODE 0–4 on Level 2.

The 11 complete guide programs produced 19 builds and 19 verified executions. Input uses real emulated keyboard events; OS-9 exit results come from the independent supervisor. Viewers verify panning in both directions, pixels, launcher preservation and return to BASIC.

## Memory

Target IR reports `Cell=3`, `Style=2`, `Font=8` and `Keyboard<NoInput>=14` bytes on the 16-bit target. Pixel buffers, retained canvases and editable font data are additional caller storage.

| Observed case | Peak stack bytes |
|---|---:|
| `console_terminal` | 530 |
| `console_framebuffer` | 30 |
| `console_hdb_display` | 47 |
| `console_bitmap_pmode4` | 245 |
| `console_bitmap_sg24` | 243 |

These calibrated observations cover only the listed `rust_entry` vectors and their nested calls/interrupts. They exclude CRT/BASIC outside that interval and are not whole-program limits.

Evidence: `build/coco-library-validation.json`, `build/coco-split-release/summary.json`, `build/coco-library-executions-verified/summary.json`, `build/coco-layout-release/layout.json` and `build/coco-stack-release/summary.json`. Reports retain source/dependency hashes and artifact hashes; the consolidated audit rejects changed console dependencies.

[Reproduce](validation.md).

## All-RAM / swap

The subsequent all-RAM increment passed 286 Python tests, 29 runtime tests, five cache fault/retry tests and one borrow compile-fail test. Ten emulator configurations cover Disk BASIC/HDB-DOS, 6/8 KiB caches, 40/96 KiB files and the 51-column viewer. Upper code executes above `$8000` in these builds; every persisted byte is independently checked. Two ordinary std cases and the missing-output negative control passed on HDB-DOS, and a Cargo/std product returned to BASIC.

[Compact evidence](../../tests/results/all-ram-swap-2026-12-18.json). [All-RAM profile](all-ram.md) and [storage API](swap.md).

## pt-BR fonts, attributes and 42-column PMODE 4

This increment passed 28 console tests with fonts, 20 without graphics, 12 graphics tests with fonts/embedded-graphics and 286 Python tests, plus doctests and bilingual documentation checks. Pixel-oracle tests cover typed and dynamic renderers in PMODEs 0–4 and SG8/12/24, including normal/bold/underline/both, clipping and memory guards. The native case passed eight vectors across four configurations: Disk BASIC, HDB-DOS and NitrOS-9 L1/L2. All eight complete viewers (32/40/42/51 columns × Disk BASIC/HDB-DOS) passed with real key events, panning, pt-BR pixels and return to BASIC; 42 columns also passed in all-RAM.

Initial failure, subsequently fixed: the complete 42-column NitrOS-9 L2 viewer built, but returned `E$NotRdy` (246) from `SS.DStat` while opening the graphics screen, before rendering. L1/L2 pixel tests use memory-backed surfaces and do not qualify that opening. Diagnosis used a temporary copy of the example; the failed result was preserved. Physical hardware was not tested.

[JSON](../../tests/results/console-ptbr-42-2026-12-18.json).

## OS-9 L2 viewer fix

The cause was `E$NoRAM` (237) from `F$MapBlk`, hidden by the driver restoring D. Initializing graphics before the keyboard SCF path resolved the allocation. The bridge now rejects error carry with B=0. The complete 42-column OS-9 L2 viewer passed independent pt-BR/attribute pixel checks, L/H/Q keys, panning and exit zero. Display tests passed seven vectors on each level (L1/L2); three bridge failure cases passed and the old-bridge negative control was correctly rejected. All 286 Python tests passed. The module grew from 22,991 to 23,033 bytes; its data/stack reservation remains 7,128 bytes.

[JSON](../../tests/results/os9-viewer-fix-2026-12-18.json).
