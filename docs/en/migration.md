[Português](../pt-BR/migration.md) · [English](../en/migration.md)

# API migration

| Before | Now |
|---|---|
| `coco_runtime::console::Terminal` | `coco_console::Terminal` |
| Trait `console::Display` | `coco_console::CellRenderer` |
| Runtime renderers and fonts | Renderers in console; `Font` in graphics |
| `HdbDisplay`/`Os9Display` take a renderer | Video guards own memory/device, without cells or fonts |
| `Mode` selects pixels inside one renderer | `Surface<M>` and `BitmapRenderer<M,B>` select static kernels |
| Runtime features `console-pmode`, `console-sg`, `console-fonts` | Console features `video`, `bitmap`, `fonts` |
| Implicit SG color behavior | Explicit policy when constructing canvas/renderer |
| Uncorrected bitmap geometry | Logical 256×192 canvas and aspect-corrected fonts |

`coco_runtime::io::Console` and simple streams remain in runtime. Do not add graphics to a program that only uses files or `stdout`.

For bitmap text, construct a RAM `MemoryBuffer` or a presentation guard and pass it to `BitmapRenderer::<Mode,_>::from_video`. Use `NativeGlyphRenderer` for VDG glyphs in semigraphics; use `NativeVdgRenderer` for basic VDG without graphics dependencies.

The viewer package becomes `coco-console-demo`, avoiding a name collision with crate `coco-console`. Its `columns40`, `columns42`, `columns51` and `os9-level2` flags remain explicit. The API does not offer 80 columns.

Aspect correction can change bitmap cell dimensions and row counts. Query renderer dimensions instead of assuming 24 rows in every mode. Supply `logical_columns * visible_rows` cells for a retained canvas.

Runtime does not reexport the new console: doing so would introduce unwanted dependencies. Update imports, manifests and locks; compile using the project wrapper. Old reports remain historical evidence for their original sources.
