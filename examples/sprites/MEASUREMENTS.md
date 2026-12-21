# Sprite delivery measurements

Measured in XRoar CoCo 1/2, fixed SAM slow clock, O2 and fat LTO.
Drawing includes background restoration, both collision indicators, and three sprites.
Cycles cover `sprites_draw_begin` to `sprites_draw_end`, excluding presentation.

| Mode | Linked payload bytes | DECB file bytes | Draw cycles (min–max) | FS edge to first SAM write |
|---|---:|---:|---:|---:|
| pmode3 | 10397 | 10407 | 1,617,431–1,653,310 | 138 |
| pmode4 | 11311 | 11321 | 1,453,817–1,478,850 | 132 |
| sg24 | 12277 | 12287 | 1,989,009–2,021,690 | 1105 |

Writable static application/runtime storage: 3 bytes `.data`, 2 bytes `.bss`,
plus the 256-byte reserved direct page (261 bytes total). Code and read-only
frame data also reside in RAM and are included in linked payload size.
At about 0.895 MHz, drawing alone takes approximately 1.62–2.26 seconds
per frame. This implementation favors a small, general pixel renderer; it is
not suitable for fast action animation without further optimization.

Video pages: 12,288 bytes. Heap: zero. No additional full-screen background buffer.
The 2 KiB primitive-table reservation remains unused. Mailbox: $4C00–$4C1F.

The traced first draw of each mode reached a global minimum S=$4141. Each
coco_main entry had S=$432B, so a conservative observed drawing peak is 492 bytes
including its return address, across these three samples. This is an observed
peak, not a proof of all possible paths; initialization and other poses are not
instruction-traced for stack maxima.

Validation: 14 presented frames per mode, every framebuffer byte compared to
an independent pixel oracle; all frames checked for writes to the displayed bank.
All three modes observed a new FS low-to-high interrupt flag while IRQ/FIRQ were
masked, followed by the measured SAM write. Timeout was induced inside the actual
8192-iteration hardware wait by temporarily replacing the FS status load in
emulator RAM, then restoring it; the visible page stayed unchanged, and the next
draw restored and presented the same hidden page successfully. Space was injected
through the ROM keyboard scanner to advance modes and return normally.

Host validation: all coco-graphics tests and doctests passed (including five
sprite tests), plus two converter tests. Physical hardware has not been tested.

The flat DECB writer emits a wrong origin when the reserved LUT section is empty.
The demo builder checks this exact map layout and startup signature and corrects
the DECB load address from $4400 to $4D00 before packing the delivery disk.
This normalization is specific to the demo; no SDK/linker sources are changed.

Evidence: `build/sprites-validation-delivery/summary.json` and its instruction
trace; disk/build metadata in `build/sprites-demo/manifest.json`.
