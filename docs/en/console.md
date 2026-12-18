[Português](../pt-BR/console.md) · [English](../en/console.md)

# coco-console

`Terminal<R: CellRenderer>` implements a heap-free terminal. ANSI state, cursor and logical content do not depend on graphics. `CellDisplay` serves RAM/tests; `NativeVdgRenderer` uses VDG glyphs. `Os9TextScreen` provides mapped native text without depending on graphics.

With `video`, `NativeGlyphRenderer` retains 32×16 in SG4/8/12/24 by repeating glyph bytes across fetch rows. These are raw bytes, not canonical SG pixels. With `bitmap`, prefer `BitmapRenderer<M,B>`: the mode is static and only its kernels are linked. `TextRenderer`/`Framebuffer` allow runtime selection, but including all modes can exceed DECB RAM; they are conveniences, not the small-program choice.

## State and output

`Terminal::new(renderer)` does not retain a second grid. `with_canvas(renderer, logical_columns, cells)` takes caller memory of at least `logical_columns*visible_rows` cells and initializes its prefix. Each `Cell` occupies three bytes. Rust coordinates are zero-based `(column,row)`; ANSI uses base one.

The API provides clear/erase, absolute/relative positioning, cursor save/restore and visibility, characters/strings/lines, character/line insertion/deletion, scrolling margins, style, redraw, flush, reset and close. `put_char(u8)` bypasses escape interpretation; `write_bytes`/`write_str` interpret it. `core::fmt::Write` supports `write!`/`writeln!`.

`batch().at(...).text(...).down(...).left(...).finish()` executes immediately, retains the first error and skips subsequent commands. It does not build an intermediate string. Writes can be partial on errors. `reset` and `redraw` offer recovery where a retained grid is available.

The terminal is byte-oriented, not a Unicode terminal. Rust string output passes its UTF-8 bytes to the parser; use ASCII or explicitly encoded single-byte glyphs. `read_char` maps one byte to a Rust `char` and does not assemble UTF-8 sequences. Native VDG rendering maps to the hardware character set; a bitmap font can supply another single-byte glyph range.

## Scrolling, wrapping and panning

Automatic scrolling and wrapping are independent and initially enabled. Wrapping is deferred until the next printable character after the last column. Disabling it allows logical lines wider than the screen when a canvas exists. At the logical limit, additional characters are clipped until movement, CR or LF.

Panning is manual, horizontal and shared across rows; it does not move the logical cursor. Off-screen cursors are hidden. Panning is unavailable without a retained canvas. There is no automatic cursor following or hidden history.

LF goes to column zero on the next row. At the region's last row, automatic scrolling shifts content and blanks the last row. With scrolling disabled, LF remains on that last row at column zero; following output overwrites content without clearing the remaining suffix. Explicit scroll operations still work. `set_scroll_region(top..bottom)` uses an exclusive end and leaves outside headers/footers fixed.

## Practical ANSI/VT100

| Escape | Operation |
|---|---|
| `CSI n A/B/C/D` | Up/down/right/left; omitted or zero = 1 |
| `CSI n E/F/G`, `CSI n d` | Next/previous line, absolute column, absolute row |
| `CSI row;column H/f` | Absolute position |
| `CSI 0/1/2 J/K` | Erase through end/start/all of screen or line |
| `CSI n S/T` | Scroll up/down |
| `CSI n @/P/X`, `CSI n L/M` | Insert/delete/erase characters; insert/delete lines |
| `CSI top;bottom r` | Inclusive ANSI margins; no parameters resets the region |
| `ESC 7/8`, `CSI s/u` | Save/restore cursor and style |
| `ESC D/E/M` | Index, next line, reverse index |
| `CSI ?7 h/l`, `CSI ?25 h/l` | Wrapping and cursor visibility |
| `CSI ... m` | SGR 0, 1/22, 4/24, 7/27, 30–37/39, 40–47/49 |
| `ESC c` | Reset and clear |

In Rust strings ESC is `\x1b`; for example, `"abc\x1b[2B\x1b[30Ddef"`. Sequences may span writes. CSI parsing is bounded to eight 16-bit parameters and 64 bytes. CR, LF/VT/FF, BS, eight-column HT and BEL are recognized; supported control strings are ignored through a terminator. This is not full xterm/VT100 emulation: no mouse, alternate screen or terminal reports.

## Fonts, colors and columns

`BitmapRenderer::<M,_>::from_video(video,font,columns,policy)` requires an explicit policy. Columns are 32, 40 or 51 and must fit with [aspect correction](aspect.md). Use 8/6/5×8 or ×12 fonts for PMODE 4; PMODE 3 normally uses 4×8/12. SG 2×6 fonts retain 32 columns with fewer rows.

`AnsiPalette` makes eight-color ANSI approximation explicit: indices 0/1 for monochrome, 0..3 for color PMODEs and black/inks for SG. `set_palette` validates its arrays. Inverse swaps foreground/background; bold and underline are bitmap approximations. Native glyphs have limited attribute support.

`font_mut` edits glyph bytes. Changing width/height invalidates subsequent drawing; cursor cleanup retains original metrics for safe restoration. The software cursor is reversible and removed before copies and drawing.

`cell(column,row)` returns `None` without a retained canvas or outside its bounds. Coordinates and panning clamp to the valid grid; invalid sizes and regions report `InvalidInput`. Drawing operations after `close()` return `Closed`; repeated close is allowed. Renderer-specific unsupported operations and I/O failures propagate through `Error`. Use explicit `close()` to observe resource restoration errors.

## Input

`Keyboard<I>` offers `try_read_byte/char/key`, `read_byte/char/key`, `input_ready`, `finish_escape`, `read_line` and `close`. `None` means no byte is ready; EOF is `UnexpectedEof`. `read_line` uses caller storage without echo, recognizes Enter/backspace/delete and reports Enter, EOF or full buffer.

Select `KeyEncoding::ColorBasic`, `Os9` or `Ansi`. Native arrows are normalized; raw bytes remain accessible. Some codes overlap control characters. ANSI input retains fragmented sequences; applications can resolve standalone Escape using their timeout and `finish_escape`. Blocking input uses three idle periods.

`FirmwareInput` retains one lookahead byte for readiness. `Os9Input` requires an exclusive SCF path, uses `SS.Ready` and raw reads, and restores options on close. `ReaderInput` supports blocking file/pipe input; it does not invent nonblocking readiness for them.

See the [complete viewer](../../examples/console/src/lib.rs), [native text](../../examples/console-native/src/lib.rs) and [editable font](../../examples/console-fonts/src/lib.rs) programs.
