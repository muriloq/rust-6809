[Português](../pt-BR/getting-started.md) · [English](../en/getting-started.md)

# Getting started

Run commands from the repository root. Prepare the pinned toolchain first, following the [main README](../../README.md). Examples use the existing wrapper; the system Rust compiler cannot generate 6809 code by itself.

A complete program contains `Cargo.toml`, a `staticlib` library, `#![no_std]`, `extern "C" fn coco_main() -> u16` and a panic handler. Examples return zero on success and a nonzero failure code. See the [minimal I/O source](../../examples/runtime-io/src/lib.rs) and its [manifest](../../examples/runtime-io/Cargo.toml).

```sh
python3 tools/cargo_coco.py --manifest-path examples/runtime-io/Cargo.toml --target decb --release --output build/demo-io
python3 tools/cargo_coco.py --manifest-path examples/runtime-io/Cargo.toml --target os9 --release --output build/demo-io-os9
```

On Disk BASIC/HDB-DOS, mount `test.dsk` and run `RUN "TEST"`. On OS-9, copy `test.os9` as `application`, enable execution and run it on the appropriate device. Packaging is not execution evidence: build records say `NOT_RUN` until a product test executes them.

For examples using reserved video RAM:

```sh
python3 tools/cargo_coco.py --manifest-path examples/video-hdb/Cargo.toml --target decb --release --console-buffer --output build/demo-video
```

The generated launcher uses `PCLEAR 7` and `CLEAR 200,&H3EFF`. The framebuffer occupies `$0E00..$25FF`; the optional canvas occupies `$2600..$37FF`. Do not manually load these products without reserving memory. The DECB program region remains bounded; oversized builds fail at link time.

## Features

| Crate | Feature | Effect |
|---|---|---|
| runtime | `alloc`, `hashmap`, `atomics`, `arc` | Existing optional services; consult platform support |
| graphics | `fonts` | Supplied ASCII fonts in addition to the basic font type |
| graphics | `embedded-graphics` | Implements `DrawTarget`; disabled by default |
| console | `video` | Video integration and VDG glyphs in SG modes |
| console | `bitmap` | Implies `video`; typed bitmap text |
| console | `fonts` | Implies `bitmap`; enables supplied fonts |

No graphics feature is enabled by default. The examples' `os9-level2` feature explicitly selects the kernel and device; names such as `/term` do not identify the system level. `video-os9` and `console-native` use `/term` on Level 1 and `/v1` on Level 2.

For applications outside this tree, provide the assembler driver with `COCO_GRAPHICS_CC` and archiver with `COCO_GRAPHICS_AR`, or supply `COCO_GRAPHICS_ARCHIVE`. Host reference kernels do not require the native archive.

## Copying an OS-9 program

Use a writable copy of a compatible boot disk. With the disk unmounted from the emulator, the host utility can copy and enable the module:

```sh
.sources/toolshed/build/unix/os9/os9 copy -r build/demo-io-os9/test.os9 /tmp/work.dsk,CMDS/application
.sources/toolshed/build/unix/os9/os9 attr -q -e -pe -pr /tmp/work.dsk,CMDS/application
```

After booting that copy, run `application` from the OS-9 shell. File examples require a writable current directory. Video examples require the dedicated VDG configuration described in the [video guide](video.md); serial/window output alone does not provide mapped VDG memory. For HDB-DOS disk handling see the [existing HDB-DOS guide](../hdbdos.md).

`COCO_GRAPHICS_ARCHIVE` must point to a file named `libcoco_graphics.a` containing `coco_gfx_fill` and `coco_gfx_copy` with the documented pointer-packet ABI. The build script adds its directory to the link search path.

For upper RAM, use `--all-ram` with target `decb`; [memory budgets and firmware contracts](all-ram.md).
