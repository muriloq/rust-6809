[Português](../pt-BR/index.md) · [English](../en/index.md)

# Rust libraries for the CoCo

These libraries serve `#![no_std]` applications using this repository's 6809 toolchain. They do not provide threads, networking or unwinding. Service availability depends on the system and hardware.

| Library | Responsibility | Required dependencies |
|---|---|---|
| `coco-runtime` | I/O, files, firmware, memory, math and OS-9 services | `libm`; no graphics library |
| `coco-graphics` | Surfaces, colors, primitives, fonts and kernels | `core` |
| `coco-video` | Video ownership, drivers and presentation | runtime and graphics |
| `coco-console` | Terminal, ANSI and input | runtime |

Runtime and the default console do not depend on graphics or video. Linker garbage collection reduces linked bytes; disabling a feature also removes the compilation dependency. These are distinct checks.

## Guides

- [Getting started](getting-started.md): toolchain, Cargo, builds, loading and execution.
- [Runtime](runtime.md): services that do not require graphics.
- [Graphics](graphics.md): modes, colors, memory, conflicts and drawing.
- [Aspect ratio](aspect.md): coordinates and 4:3 correction.
- [Video](video.md): HDB-DOS, OS-9, drivers and resource cleanup.
- [Console](console.md): text, ANSI, keyboard, fonts and panning.
- [Complete programs](examples.md): sources, commands and expected results.
- [API reference](api.md): public declarations, including conditional APIs.
- [Migration](migration.md): changes from the previous API.
- [Validation](validation.md): tests, evidence, RAM and stack.

Physical modes are independent of BASIC's 1536-byte pages. Drawing in RAM does not select a hardware mode. A mode available in RAM may not be presentable on the current machine or driver.

[Recorded verification](results.md).

- [All-RAM launch profile](all-ram.md).
- [Disk-backed storage and caching](swap.md).

- [Release alpha: installation, support and qualification](release.md).

- Start with [console-native](../../examples/console-native/src/lib.rs) for the terminal API and [graphics-ram](../../examples/graphics-ram/src/lib.rs) for typed lines, clipping, and circles. The [console integration example](../../examples/console-demo/src/lib.rs) adds native input and VSYNC. The graphics tour and [circle and fonts demo](circle-fonts.md) use precompiled masks to exercise native painting and presentation.
- [HDB-DOS graphics tour](graphics-tour.md): nine modes, readable fonts, square dots and stationary pages.

- [Circle and four fonts](circle-fonts.md): green PMODE 4, four fonts together and a radius-77 circle.
