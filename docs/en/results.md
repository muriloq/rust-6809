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
