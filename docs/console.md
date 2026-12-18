# CoCo terminal library

`coco_runtime::console` provides a `no_std`, allocation-free terminal with an
incremental practical ANSI/VT100 parser, direct Rust methods, pluggable `Display`
and `Input` traits, editable fonts and optional horizontal panning. Existing
`coco_runtime::io::Console`, standard streams and their redirection behavior
remain available with their original semantics.

## Output and drawing

```rust,ignore
use coco_runtime::console::{Cell, Terminal};
// Obtain a display from the platform adapters below.
let mut cells = [Cell::BLANK; 160 * 16];
let mut terminal = Terminal::with_canvas(display, 160, &mut cells)?;
terminal.write_str("Hello\x1b[2B\x1b[5Dworld")?;
terminal.batch()
    .at(4, 2).text("+---+")
    .down(1).left(5).text("|   |")
    .down(1).left(5).text("+---+")
    .finish()?;
```

`Terminal::new(display)` needs no retained canvas. `with_canvas` accepts at least
`logical_columns * visible_rows` cells and initializes the used prefix. A `Cell`
occupies three bytes: glyph, packed foreground/background colors, attribute flags.
The renderer itself needs its framebuffer but no second character grid. There is
no heap, global cursor, background task or mandatory scrollback buffer.

Methods include `clear_screen`, `erase_screen`, `erase_line`, `move_to`, `home`,
`move_up/down/left/right`, `save_cursor`, `restore_cursor`, `set_cursor_visible`,
`write_char`, `put_char`, `write_str`, `write_bytes`, `write_line`, `newline`,
`insert_chars`, `delete_chars`, `insert_lines`, `delete_lines`, `scroll_up/down`,
`set_scroll_region`, `reset_scroll_region`, `set_style`, `redraw`, `flush`, `reset`
and `close`. Rust coordinates are zero-based `(column, row)`. Cursor movement
clamps at boundaries and never scrolls. `put_char(u8)` bypasses escape/control
interpretation but still uses the selected font's glyph encoding.

`core::fmt::Write` supports `write!` and `writeln!`; the runtime `io::Write` trait
supports streamed bytes. Text strings use ASCII/Latin-1 glyph numbers; Unicode
scalars above U+00FF become `?`. Missing bitmap glyphs use `?` where supplied.
Native VDG output uses its limited hardware character set and uppercase mapping.

Batches execute immediately, retaining the first error and skipping subsequent
commands; `finish()` returns that error. They neither allocate nor buffer strings.
Display I/O errors can leave partial output; `reset`/`redraw` provide recovery.
`close` is explicit and fallible; drop attempts cleanup without panicking.

## Scrolling, wrapping and panning

```rust,ignore
terminal.set_auto_scroll(false)?;
terminal.set_line_wrap(false)?;
terminal.pan_right(20)?;
terminal.pan_left(10)?;
terminal.set_viewport_column(0)?;
```

Automatic vertical scrolling and wrapping default to enabled and are independent.
Wrapping is deferred until the next printable character after the rightmost logical cell.
With wrapping off, output continues through the retained logical line. At its
configured maximum width, extra characters are clipped until a cursor operation,
carriage return or newline moves back into the canvas. Without a canvas, the
logical width equals the physical screen width and clipped text is not retained.

Panning is always manual, affects every row together and never changes text or
the logical cursor. An off-screen cursor is hidden. Panning requires a canvas;
its offset clamps to the last complete visible viewport. It is not ANSI `CSI S/T`,
which explicitly scroll text vertically. There is no automatic follow-cursor mode.

LF starts at column zero on the next row. At the bottom of the scrolling region,
automatic scrolling shifts its contents upward and blanks the last row. With
that option off, LF stays on the bottom row at column zero; subsequent output
overwrites that row without clearing the untouched suffix. Explicit scroll
methods still work when automatic scrolling is disabled. Erased/vacated cells
use the current style. No history is retained beyond the region.

`set_scroll_region(2..14)` selects zero-based rows 2 through 13 and homes the
cursor. Header/footer rows remain fixed. Scrolling also moves off-screen canvas
columns, so horizontally panned text stays attached to its line.

## Displays and fonts

| Mode | Framebuffer | Native glyphs | Bitmap geometry |
|---|---:|---|---|
| VDG | 512 bytes | 32×16 | Fixed hardware font |
| SG12 | 3072 bytes | 32×16 | 64×96 coarse pixels |
| SG24 | 6144 bytes | 32×16 | 64×192 coarse pixels |
| PMODE 3 | 6144 bytes | — | 128×192, four colors |
| PMODE 4 | 6144 bytes | — | 256×192, two colors |

`Mode::supports(columns, font)` checks a requested combination, including enabled
features. Column presets are **32, 40 and 51**. Font cell width times columns must
fit the pixel width; row count is pixel height divided by cell height. Typical
PMODE 3 text uses 4×8/4×12 fonts for 32 columns. Typical PMODE 4 uses 8-, 6-, or
5-pixel cells for 32, 40, or 51 columns, with 8- or 12-pixel heights. PMODE 3's
narrower bitmap cannot fit those same wider fonts at 40/51 columns.

SG native text repeats each VDG character through the SAM fetch rows, preserving
the native 32×16 appearance. Optional SG bitmap fonts draw in its coarse pixel
grid: 2×6 produces 32×16 in SG12 and 32×32 in SG24. This sacrifices legibility;
native glyphs are the recommended SG text presentation. SG12/24 requires a
CoCo 1/2 VDG and is unsupported on CoCo 3.

The default crate features include `console-pmode` and `console-sg`. Disable
default features for a VDG-only renderer; enable either backend independently.
`console-fonts` adds supplied ASCII fonts: `FONT_5X8`, `FONT_6X8`, `FONT_8X8`,
`FONT_4X8`, corresponding `*X12` variants, and the coarse `FONT_2X6`. Unreferenced
font tables are removed by section garbage collection. All are original simple
bitmap glyph definitions, with no dependency on a distributed ROM font.

`Font::new(bytes, first_glyph, width, height)` borrows an immutable font;
`Font::from_mut` permits `set_glyph` and `data_mut`. Rows are consecutive MSB-first
bytes, one byte per glyph scanline; widths are 1–8, heights 1–32. Cell dimensions
include spacing. Keep a font's dimensions fixed while attached to a display.

```rust,ignore
let mut glyphs = FONT_5X8;
let font = Font::from_mut(&mut glyphs, 32, 5, 8)?;
let display = Framebuffer::bitmap(Mode::Pmode4, memory, font, 51)?;
let mut terminal = Terminal::with_canvas(display, 160, cells)?;
terminal.display_mut().font_mut().unwrap()
    .set_glyph(b'A', &[0x70, 0x88, 0x88, 0xf8, 0x88, 0x88, 0x88, 0])?;
terminal.redraw()?;
```

`Framebuffer` clears its backing memory, including unused margins, and checks
buffer bounds. Cursor drawing is reversible and removed before rendering/copying.
Native VDG approximates attributes with inverse video; bold/underline and per-cell
ANSI colors have no native equivalent. Bitmap renderers draw bold/underline and
inverse. PMODE 4 uses foreground/background bit polarity; ANSI colors do not
create additional hardware colors. PMODE 3 uses palette indices modulo four and
its fixed hardware palette. SG pixels share one foreground color per pair and
always have a black background. Bell is optional through the display trait; the
raw framebuffer does not claim an audio device.

## HDB-DOS / Disk BASIC

`HdbDisplay::claim(framebuffer, previous_video_state, machine, alternate_colors)`
selects SAM/VDG registers and restores the supplied previous state on close.
SAM video registers are write-only, so the caller must supply their real previous
state (`VideoState::BASIC` is the ordinary 32×16 screen at $0400). Previous screen
contents are not backed up. The guard preserves shared PIA bits and masks
interrupts only for register updates. Never mix it with BASIC text output or
another display owner.

Framebuffer RAM must be exclusively reserved, aligned to 512 bytes and below
$8000. On CoCo 3 the caller must already select CoCo 2 compatible video; SG12/24
is rejected. Font/canvas storage must not overlap BASIC work areas, code or stack.

The example uses the opt-in linker layout `runtime/console-buffer.ld`:
framebuffer $0E00–$25FF, canvas $2600–$37FF, existing program/DP layout retained.
Build it with:

```sh
python3 tools/cargo_coco.py --manifest-path examples/console/Cargo.toml \
  --target decb --release --console-buffer --output build/console-example
# Add --features columns40 or --features columns51 for PMODE 4.
```

The packaged `TEST.BAS` launcher reserves the low-RAM pages with `PCLEAR 7`
and `CLEAR 200,&H3EFF` before loading `TEST.BIN` and executing it. Run
`RUN "TEST"` from BASIC. For manual loading, issue those reservation commands
before `LOADM "TEST.BIN":EXEC`. The linker fragment provides checked symbols; it does not issue
BASIC commands or allocate BASIC's pages at runtime. The default 16 KiB program
region remains enforced. Use release/size optimization and LTO for the full ANSI
parser; oversized builds fail rather than overwriting ROM or display memory.

## OS-9 / NitrOS-9 Level 1 and 2

Build the example for Level 2 with:

```sh
python3 tools/cargo_coco.py --manifest-path examples/console/Cargo.toml \
  --target os9 --release --features columns51,os9-level2 \
  --output build/console-example-os9
```

Omit `os9-level2` for Level 1. This feature selects the kernel level and the
default device (`/v1` for Level 2, `/term` for Level 1).
`COCO_CONSOLE_DEVICE` overrides the device path only; the kernel level must
still match the installation.

Open a dedicated VDG device with `File::options().read(true).write(true).open`.
`Os9Display::native(file, mode, Os9Level::One/Two)` or `bitmap(..., level)` owns
the path. `SS.AlfaS` and `SS.DStat` allocate/map the driver's display memory;
software font rendering then uses that mapped buffer. The application never
programs display registers. Level 2 mappings created by the guard are released
through `F$ClrBlk`; pre-existing mappings are retained.

Use `/term` on a normal Level 1 VDG installation and a VDG descriptor such as
`/v1` on Level 2. A CoWin, serial or redirected path lacking these mapping
services is unsupported; inherited standard streams retain their usual behavior.
Supply the correct OS level. Own the console exclusively, begin in alpha mode
with no existing graphics allocation, and return to the standard visible cursor.
Input/output options are restored before closing paths; drop makes a best-effort
attempt. Mapped screen memory must not escape the display guard.

VDG drivers support PMODE 3/4 when an 8 KiB system logical mapping block is
available on Level 2. A windowed configuration may exhaust that address space
even with unused physical RAM; use a VDG-only boot configuration for PMODE text. The optional **Level 1** SG extension is
built with `python3 tools/build_console_driver.py --output build/console-driver`.
It produces a CoVDG replacement and preserves upstream notices in generated
source. Its private GetStat $CC probe returns X=$4354, Y=1; SetStat $CC selects
SG12 (X=4) or SG24 (X=6) after the existing driver allocates a graphics screen.
Unsupported drivers are probed before requesting SG mode. The extension requires
exclusive console use and does not implement cross-terminal SG mode switching.
Installation is opt-in; the build tool never replaces an installed boot module.

`tools/console_media.py` prepares private NitrOS-9 test disks, preserving source
boot images. It installs the Level 1 extension or a Level 2 VDG-only console configuration
with a VDG descriptor and CoVDG module, leaving system mapping space for PMODE. It preserves the boot track and creates a contiguous OS9Boot before
copying files. It does not alter Tandy boot disks.

## Input

`Keyboard<I>` exposes `input_ready`, `try_read_byte/char/key`, blocking
`read_byte/char/key`, and caller-buffer `read_line`. `None` means no byte is ready;
EOF is distinct. `LineRead` reports Enter, EOF or a full buffer. The small line
editor recognizes CR/LF, backspace and delete without echo, collapsing CRLF across
calls. A full buffer leaves the remainder unread.

Use `FirmwareInput::new(&mut firmware)` on HDB-DOS. It retains a one-byte
lookahead for readiness so queries do not lose a key. `Os9Input::claim(file)`
uses `SS.Ready` and raw `I$Read`, saves/restores path options and yields OS ticks
while blocking. Keep readers exclusive. `ReaderInput(reader)` supports blocking
redirected file/pipe reads and reports unsupported nonblocking readiness.

Choose `KeyEncoding::ColorBasic`, `Os9`, or `Ansi`. Native arrow codes are
normalized separately from ANSI sequences; raw byte/character methods always
remain available. BASIC encodes Up as `^`, so that encoding cannot distinguish
the two. Native arrows also share codes with control characters; use raw input
when that distinction matters.

ANSI keyboard decoding retains fragmented CSI/SS3 sequences. Event loops call
`finish_escape()` after their own timeout to resolve a standalone Escape. Blocking
`read_key` waits three idle intervals (OS ticks on OS-9). Unknown sequences become
`UnknownSequence`. Input and display ownership are separate, so an application
may combine a local display with another input transport.

## Supported output escapes

Strings embed ESC as `\x1b`. CSI is `ESC [`; sequences may span writes. At most
eight 16-bit parameters and 64 bytes are parsed per CSI; unsupported/malformed
sequences are consumed without allocating. OSC/DCS/APC/PM strings are ignored
through BEL or ST. CAN/SUB cancels a partial sequence.

| Sequence | Operation |
|---|---|
| `CSI n A/B/C/D` | Up/down/right/left; omitted or zero count means one |
| `CSI n E/F/G`, `CSI n d` | Next/previous line, absolute column, absolute row |
| `CSI row;column H/f` | One-based absolute position |
| `CSI 0/1/2 J/K` | Erase to end/start/all of screen or line |
| `CSI n S/T` | Explicit scroll up/down |
| `CSI n @/P/X` | Insert/delete/erase characters |
| `CSI n L/M` | Insert/delete lines in the scrolling region |
| `CSI top;bottom r` | Inclusive scrolling margins; no parameters resets |
| `ESC 7/8`, `CSI s/u` | Save/restore cursor and style |
| `ESC D/E/M` | Index, next line, reverse index |
| `CSI ?7 h/l` | Enable/disable wrapping |
| `CSI ?25 h/l` | Show/hide cursor |
| `CSI ... m` | SGR 0, 1/22, 4/24, 7/27, 30–37/39, 40–47/49 |
| `ESC c` | Reset terminal state and clear |

CR, LF/VT/FF, BS, eight-column HT and BEL are recognized. Erasing does not move
the cursor; `clear_screen` clears and homes it. Automatic vertical scrolling has
no invented ANSI control sequence; configure it through the Rust API. This is a
documented practical subset, not full VT100 or xterm emulation: no terminal
reports, alternate screen, mouse protocol or VT100 character-set switching.

## Verification

Run `python3 tools/test_console.py --output build/console-check` for host tests,
release target cases, real keyboard events and private-driver media checks.
`--host-only` runs host checks without starting an emulator. Detailed results and
source hashes distinguish executed coverage from build-only examples. The
qualification results below give the executed matrix and memory limits.

The current SDK can retain its FPO9 startup binding when linking runtime objects,
even for a console-only test. The qualification runner makes the SDK's `FPO9`
module available in each private disk's commands directory. This is an SDK
startup dependency, not floating-point arithmetic in the terminal implementation.

## Qualification: 2026-12-18

[Recorded results](../tests/results/console-2026-12-18.json) preserve source hashes,
section sizes, artifact hashes and exact coverage. The release campaign passed
**24 configurations / 94 verified emulator executions**, 25 console host tests,
21 existing runtime tests (also repeated without default features), 278 Python
unit tests and two target compile-fail ownership checks.

| Executed coverage | Profiles |
|---|---|
| Terminal semantics and framebuffer fixtures | Disk BASIC, HDB-DOS IDE, NitrOS-9 L1/L2, Tandy L2, beta L2 and windowing |
| Actual display selection/rendering | Disk BASIC and HDB-DOS: VDG, SG12/24, PMODE 3, PMODE 4 at 32/40/51 columns |
| OS-managed mapped displays | NitrOS-9 L1: all modes; NitrOS-9 L2 VDG-only profile: native VDG and PMODE 3/4 |
| Real keyboard press/release, raw input and path-option restoration | All five OS-9 profiles above |

Three additional unchanged-binary executions used the calibrated stack observer:
527 bytes peak for the terminal/canvas workload, 185 bytes for the framebuffer
workload, and 249 bytes for display ownership. These cover `rust_entry` through
return, including nested calls and interrupts during that interval; they are not
universal stack bounds or OS-9 application stack measurements.

Target LLVM IR gives these actual **16-bit** state sizes:

| State | Bytes, excluding pointed-to buffers |
|---|---:|
| Cell / style | 3 / 2 |
| Font metadata | 8 |
| Framebuffer renderer | 24 |
| Terminal with framebuffer renderer | 78 |
| HDB-DOS display guard / firmware input | 29 / 4 |
| OS-9 display guard / input session | 84 / 37 |

Add the selected framebuffer (512/3072/6144 bytes), optional canvas
`3 * logical_columns * rows`, and font data (eight or twelve bytes per glyph for
those presets). ROM-backed fonts need no writable glyph copy; editable copies do.
No Rust heap allocation is required. Linked section sizes are recorded per test
and include transport/SDK code; they are not presented as standalone library size.

The packaged 32- and 51-column Disk BASIC viewers passed two additional
interactive executions: physical key events pan right and left, then quit back
to BASIC with the launcher program preserved. These runs are separate from the
94 regression executions. The 51-column OS-9 viewer was built but its complete
interactive loop was not executed; its display and input components were tested
separately as listed above.
The OS-9 example keeps its canvas in BSS, avoiding an initialized second copy in
the module. O2 release/size+LTO is the qualified configuration; O0 is not claimed.

Reproduce the supplementary measurements after the main qualification:

```sh
python3 tools/report_console_layout.py --artifacts build/console-check \
  --output build/console-check/layout
python3 tools/profile_console_stack.py --artifacts build/console-check \
  --output build/console-check/stack
python3 tools/test_console_example.py --package build/console-example \
  --columns 32 --output build/console-example-execution
```

For the second viewer check, build with `--features columns51` into a separate
package directory and pass that directory with `--columns 51`.
