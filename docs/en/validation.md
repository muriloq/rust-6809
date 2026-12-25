[Português](../pt-BR/validation.md) · [English](../en/validation.md)

# Validation and diagnosis

Tests distinguish verified execution, successful build without execution, unsupported configurations and failures. Never interpret `NOT_RUN` as executed coverage. Detailed results preserve sources, artifacts and profiles.

```sh
python3 tools/test_console.py --output build/console-check --jobs 3
python3 tools/test_library_examples.py --output build/library-example-builds --jobs 3
python3 tools/execute_library_examples.py --builds build/library-example-builds --output build/library-example-runs --os9-boot build/console-check/media/l2/boot.dsk
python3 tools/smoke.py --manifest tests/graphics.json --group graphics --target decb --opt 2 --results-dir build/graphics-decb
python3 tools/smoke.py --manifest tests/graphics.json --group graphics --target os9 --os9-profile nitros9-l1 --os9-profile nitros9-l2 --opt 2 --results-dir build/graphics-os9
python3 tools/check_library_docs.py
```

Use fresh output directories. Console qualification includes host tests, the DECB envelope, HDB-DOS IDE, five OS-9 profiles, real keys, ownership guards and private driver disks. The examples runner builds complete programs; the product executor records executions separately.

On the host set `CARGO_HOME` to `.tools/cargo`, `RUSTC` to `.tools/bootstrap/bin/rustc` and `RUSTDOC` to `.tools/bootstrap/bin/rustdoc`. Use absolute paths in these variables. For the target the wrapper selects the 6809 compiler. Generate HTML reference with the documentation builder command.

Graphics tests check independent packing, nine geometries, VDG phases, shared attributes, rejection without modification, overlap, clipping, fonts and aspect ratio. Terminal tests preserve ANSI/input coverage. Compile probes reject escaping borrows and concurrent firmware readers.

Account separately for module size, `.bss`, framebuffer, canvas, editable font and stack. A canvas costs three bytes per cell and is optional. A stack reservation is not a measured peak. Prioritize linked bytes and identify profiles that actually executed.

## Common problems

| Symptom | Check |
|---|---|
| Linker reports RAM above `$8000` | Use a typed renderer, release/size+LTO and reserved buffers; retain the bound |
| Invalid font/layout | Check columns, corrected zoom and integral cell dimensions |
| `NonCanonical` | Raw/alphanumeric memory is not a canonical SG bitmap |
| `ColorConflict` | Use a group/pair operation or explicitly choose another policy |
| Unsupported driver mode | Check machine, level and compatible companion |
| OS-9 L2 PMODE memory failure | Check logical mapping space, not only physical RAM |
| Keyboard appears to lose a key | Consume a nonblocking read's result before blocking |
| Error 207 before application | Process/startup allocation failed; this is not a numerical result |

Interactive examples require real keyboard events to finish. The viewer uses arrows or H/L and Q; each test records return to BASIC or native OS-9 status.

The product executor preserves the packaged entry points. DECB checks the return register, stack, direct page and the original BASIC completion strobe; OS-9 uses an independent F$Fork/F$Wait supervisor. For the interactive `/term` OS-9 input example, a marker in the independent supervisor signals a successful F$Fork, then the emulator presses a real key. The child program stays unchanged; stdin redirection is not used as keyboard stimulus. Separate console qualification also tests OS-9 key press/release on all five profiles.

A complete bitmap viewer redraw can exceed the debugger's default ten-second wait. The viewer test allows sixty seconds per stop and validates the resulting pixels and real H/L/Q input. This timeout is a test budget, not a performance guarantee.

## Optional memory measurements

```sh
python3 tools/setup_stack_profiler.py
python3 tools/report_console_layout.py --artifacts build/console-check --output build/console-layout
python3 tools/profile_console_stack.py --artifacts build/console-check --output build/console-stack
```

Layout sizes come from target LLVM IR constants, not host pointer sizes. The calibrated stack observer measures each listed `rust_entry` call through return, including nested calls and interrupts. It excludes CRT/BASIC outside that interval and does not bound arbitrary applications.

## pt-BR fonts and 42 columns

The native case checks pixels, glyph editing, cursor, attributes and the last column at 40/42 columns. For the viewer, repeat the build with `pmode4`, `columns40`, `columns42` and `columns51`, adjusting `--columns`. `--bitmap` distinguishes 32-column PMODE 4 from native VDG; `--check-text` checks lowercase, accent and attribute pixels before and after panning.

```sh
python3 tools/smoke.py --manifest tests/console.json --case console_ptbr_pmode4 --target decb --opt 2 --results-dir build/ptbr-pixels-decb
python3 tools/smoke.py --manifest tests/console.json --case console_ptbr_pmode4 --target os9 --os9-profile nitros9-l1 --os9-profile nitros9-l2 --opt 2 --results-dir build/ptbr-pixels-os9
python3 tools/cargo_coco.py --manifest-path examples/console-demo/Cargo.toml --target decb --release --console-buffer --features columns42 --output build/viewer42
python3 tools/test_console_example.py --package build/viewer42 --output build/viewer42-check --columns 42 --bitmap --check-text
```

## Complete OS-9 L2 viewer

The test uses a private VDG-driver boot disk and runs the packaged module unchanged. It observes the address returned by `SS.DStat`, checks pt-BR/attribute pixels before and after panning with real key events, and requires exit zero through `F$Fork`/`F$Wait`. Standard input is `/term`: inheriting the `startup` file prevents proper active-window selection. The debugger distinguishes identical logical addresses in kernel and user tasks. Only the available simulated drawing time is increased.

The separate bridge test injects results at the `I$Write` return and checks an error with B=0, a short write and preservation of a valid error. Injection is confined to this negative test; the positive run only observes execution and supplies emulated physical key events.

```sh
python3 tools/cargo_coco.py --manifest-path examples/console-demo/Cargo.toml --target os9 --release --features columns42,os9-level2 --output build/viewer42-os9
python3 tools/test_console_os9_example.py --package build/viewer42-os9 --output build/viewer42-os9-run --os9-boot build/console-check/media/l2/boot.dsk --columns 42
python3 tools/test_console_os9_example.py --package build/viewer42-os9 --output build/viewer42-os9-errors --os9-boot build/console-check/media/l2/boot.dsk --bridge-errors-only
```
