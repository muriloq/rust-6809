# Compiled sprites and inline assembly blitter

The recorded measurements below use the earlier 4×4 physical-pixel ball. The
current game uses an 8×8 ball; these timings do not qualify its performance.


Compiled safe Rust wins for Brickstorm’s fixed ball and common paddle poses. The general inline-assembly bitmap blitter is faster than the portable Rust bitmap path in every one of the 398 target cases tested. These are distinct comparisons: a fixed asset can embed immediate colors and offsets, while a general bitmap must read source data and handle dimensions/strides. Neither result proves a universally fastest implementation.

## Full application measurements

Three separate instrumented game disks, same 6809 slow clock, same seven fixtures, ten frames each. First two page-transition frames are retained separately; steady results below are medians of the remaining eight. Costs include input, physics, sound, restoration, drawing and synchronization. Five distinct markers and a five-cycle RTS calibrate every run.

| Workload | Procedural cycles/frame | Compiled Rust cycles/frame | Bitmap + inline asm cycles/frame |
| --- | ---: | ---: | ---: |
| ready | 29,928 | 29,792 | 29,933 |
| free_flight | 59,668 | 44,705 | 59,693 |
| brick_contacts | 59,806 | 44,847 | 59,731 |
| paddle_contacts | 104,514 | 74,672 | 89,624 |
| three_balls_four_drops_resize | 224,106 | 224,084 | 239,038 |
| stress_plus_newest_note | 238,979 | 238,962 | 246,458 |
| gate_opening | 44,774 | 44,779 | 44,838 |

Free flight improves from about 15 to 20 updates/s with compiled Rust. The moving-paddle fixture improves from about 8.6 to 12 updates/s. Crowded resize/drop scenes remain around four updates/s: restoration and other drawing dominate. Rendering itself falls from 23,200 to 21,616 cycles in free flight and from 51,080 to 33,822 cycles in the moving-paddle case. Field-boundary waiting quantizes frame time, so a small work reduction can eliminate an entire field wait. Sustained 30 Hz gameplay is still unqualified.

The selected implementation uses straight-line safe Rust stores for the 4×4 ball and eight common paddle poses: widths 48/80 and the four even horizontal byte phases. The generator emits constant offsets/colors; LLVM compiles those to the 6809. Intermediate resizing widths and clipped exits use the compact existing scanline routine. This avoids storing or compiling every possible pose. Dirty restoration, SG24 shared-byte behavior, physics and artwork are preserved.

The earlier experiments also tested ordinary Rust packed bitmaps, const-generic row copies and a cache/assembly hybrid. Generic bitmaps added overhead for the tiny ball; regenerating poses during resizing was expensive. Their raw results remain under `build/brickstorm-sprites-*`; the final table compares the selected implementation with the fresh procedural and assembly-bitmap alternatives.

## Generic bitmap interface

The API borrows caller-owned memory and returns dimension/buffer errors. It clips once before entering the kernel, supports independent padded source/destination strides, zero-size no-ops, optional AND masks and arbitrary dimensions that fit the buffers/address space. Origins and widths are in byte columns; rows are scanlines. Sub-byte alignment is handled by pre-shifted assets, as in the paddle cache. No allocation is performed. Opaque drawing is the default; masks are explicit.

```rust
use brickstorm::bitmap::{Bitmap, Error, Surface};

fn draw(memory: &mut [u8], pixels: &[u8]) -> Result<(), Error> {
    let image = Bitmap::new(pixels, 8, 13, 8)?;
    let mut screen = Surface::new(memory, 32, 192, 32)?;
    image.draw(&mut screen, 4, 100);
    Ok(())
}
```

`draw` selects the MC6809 `core::arch::asm!` kernel on target and the portable Rust implementation on the host. `blit(..., Backend)` exposes the reference and fixed-width alternatives for testing. Assembly is confined to a private function whose pointers/counts come from validated clipped slices. It preserves the hardware registers, balances the stack, preserves the interrupt-mask state and never repurposes S as a video pointer. Opaque copies use eight-byte word bursts plus word/byte tails; masked copies use four-byte bursts and tails. The assembly saves up to 18 bytes itself, in addition to compiler/caller/IRQ stack frames.

## Actual target validation and timings

398 native cases / 796 measured calls compare inline assembly byte-for-byte with the Rust reference, including row padding and external guard bytes. Coverage includes odd widths, padded strides, clipping on all edges, masked and opaque data, widths through 513 bytes and heights through 257 rows. The latter cases exercise both high bytes of the 16-bit counters. Host tests separately compare clipping/masking with a scalar oracle.

| Size in bytes × rows | Mode | Rust cycles | Inline asm cycles |
| --- | --- | ---: | ---: |
| 1×4 | opaque | 5,939 | 1,913 |
| 1×4 | masked | 8,927 | 2,136 |
| 8×13 | opaque | 17,758 | 3,616 |
| 8×13 | masked | 29,198 | 5,880 |
| 32×23 | opaque | 41,318 | 10,736 |
| 32×23 | masked | 72,046 | 25,494 |

These are whole API-call costs, including clipping/validation and markers, not isolated loop cycles. The default assembly path beats the portable Rust path in all 398 measured cases; this is measured coverage, not a claim about every possible bitmap. Register/packet preparation was optimized before the final run.

## Size, correctness and reproduction

| Game variant | Instrumented DECB binary bytes |
| --- | ---: |
| procedural | 41,719 |
| direct | 44,849 |
| asm | 45,043 |

The compiled game adds 3,130 bytes versus the procedural comparison build. Two optional cached paddle poses occupy less than 640 bytes within the existing reserved $4400–$4BFF area, not a third framebuffer. The compiled default does not read expanded paddle bitmaps. No heap is used. The source generator is deterministic and the generated image routines contain no unsafe code.

All 32 host unit tests and the public-API doctest pass. Tests cover every paddle width/alignment and clipped exit, the compiled ball, dirty-page agreement and overlapping objects. The final BRSTORM disk passes emulator boot, an independent physical-shape oracle for the actual target ball/paddle pixels, visible-page write guards, stable bottom scanlines, BASIC return and IRQ/PIA restoration. Physical hardware remains unverified.

```sh
# Compiled Rust game (default)
python3 tools/build_brickstorm.py

# Whole-game comparison, then run benchmark_brickstorm.py with matching paths
python3 tools/cargo_coco.py --manifest-path examples/brickstorm/Cargo.toml --target decb --release --all-ram --graphics-double-buffer --features benchmark --output build/brickstorm-sprites-direct/target
python3 tools/benchmark_brickstorm.py --build build/brickstorm-sprites-direct/target --output build/brickstorm-sprites-direct
# Alternatives: add procedural-sprites or asm-sprites to --features.

# Standalone native bitmap verification and call timings
python3 tools/cargo_coco.py --manifest-path examples/brickstorm/Cargo.toml --target decb --release --all-ram --graphics-double-buffer --features asm-sprites,blitter-check --output build/brickstorm-blitter-check/target
python3 tools/test_brickstorm_blitter.py

# Regenerate compiled image routines
python3 tools/compile_brickstorm_sprites.py
```

Raw results: [procedural](benchmarks/2026-12-23-sprites-procedural.json), [compiled Rust](benchmarks/2026-12-23-sprites-direct.json), [assembly bitmaps](benchmarks/2026-12-23-sprites-asm.json), [native bitmap matrix](benchmarks/2026-12-23-inline-blitter.json). Each report identifies its exact disk hash.
