# Rust implementation review for Color Computer with LLVM‑6809

> Archived review of commit `b4a0c47` and the then-current graphics/font working tree. Findings and test results below describe that reviewed snapshot; proposed refactors have not been implemented by saving this document. Emulator evidence was recorded on 2026-12-21 UTC. Links to the sibling `ebdt` checkout require that checkout alongside this repository.

**Verdict.** The compiler integration and the four CoCo libraries provide a sound basis for applications. The strongest Rust code uses caller-owned buffers, typed video modes and colors, explicit errors, and small platform adapters. Tiny Adventure’s main weakness is that game logic, memory ownership, and a timing-sensitive display driver meet at undocumented or loosely typed boundaries. The highest-value refactor is to make those boundaries explicit. Keep the measured raster, DAC, and bank-switching routines in assembly while moving ordinary parsing and state management behind safe Rust interfaces.

I reviewed `rust-6809` at `b4a0c47`, including the in-progress graphics and font changes in the working tree, and compared the audio and video routines with the supplied `ebdt` checkout and Wobblemode write-up. I made no source changes.

## 1. Implementation overview

The project uses a pinned `rustc` wired directly to LLVM‑MC6809, with separate target and runtime arrangements for Disk BASIC, cartridge ROM, and OS-9. The target documents 16-bit ordinary pointers, big-endian data, direct-page scratch, and register preservation. Independent C and assembly ABI probes are particularly valuable because Rust-to-Rust calls alone can hide a shared calling-convention error. `core`, `alloc`, and `std` have qualified subsets with target-specific limits. [Toolchain lock](../../toolchain.lock.json) · [ABI and runtime](../../docs/abi-runtime.md) · [Support matrix](../../docs/support.md)

The Rust is strongest where types express invariants. It is hardest to maintain where dense one-line functions combine allocation, pointer arithmetic, state transitions, and hardware effects. Apply `rustfmt` to hand-written code as it is touched. Give each unsafe block a local explanation of the invariant it relies on. Replace boilerplate rustdoc with specific error, panic, safety, and ownership contracts. Keep generated tables and measured instruction sequences out of formatting-only changes. The host tests also emit `unexpected_cfgs` warnings for custom target values. Declare the intended values explicitly so a misspelled target condition stays visible. [Rust Style Guide](https://doc.rust-lang.org/style-guide/) · [Rust API Guidelines on documentation](https://rust-lang.github.io/api-guidelines/documentation.html)

## 2. CoCo library quality

| Library | What works well | What to improve |
|---|---|---|
| **`coco-graphics`** | `Surface<M>` borrows caller storage, sealed modes associate colors with the correct pixel format, and semigraphics expose shared-color conflicts. `Canvas` provides lines and circles, and the optional `embedded-graphics-core` adapter uses the ecosystem’s `DrawTarget` interface. Hot kernels have a Rust host path and an assembly target path. | Treat the byte packets passed to assembly as private ABI contracts. Document bounds, overlap, and length assumptions next to the calls. Keep independent host and MC6809 byte oracles for fills, copies, and mask runs. [Modes](../../crates/coco-graphics/src/mode.rs) · [Kernels](../../crates/coco-graphics/src/kernels.rs) · [Embedded graphics adapter](../../crates/coco-graphics/src/embedded.rs) |
| **`coco-video`** | Separates drawing from presentation. The surface borrow ties framebuffer access to the display owner. `HdbDisplay` documents exclusive ownership and alignment. `Os9Display` uses driver services and tracks mappings for cleanup. | Specify restoration guarantees after partial failures. For example, `Os9Display::set_color_set` updates stored configuration before fallible driver calls complete. Define what state callers can rely on if the second call fails, and test that case and partial initialization on the OS-9 runner. [HDB-DOS display](../../crates/coco-video/src/hdb.rs) · [OS-9 display](../../crates/coco-video/src/os9.rs) |
| **`coco-console`** | Separates terminal state, rendering, and input. Caller-owned buffers keep it usable without a heap. Input distinguishes pending data from EOF and keeps raw bytes separate from decoded keys. Tests cover fragmented ANSI sequences, Portuguese text, and redirected binary input. | Make docs explicit about partial escape sequences, when a read blocks, and which visual attributes each renderer approximates. In `read_key`, the current `unwrap` follows a state invariant. Express that invariant in the branch or document it locally so a later parser change cannot quietly invalidate it. [Keyboard implementation](../../crates/coco-console/src/input.rs) · [Console tests](../../crates/coco-console/tests/console.rs) |
| **`coco-runtime`** | Uses `Result`, slice-based I/O, and target-specific adapters. The critical-section API uses a scoped token, and its guard restores the prior interrupt mask. The bounded arena has allocation, reclamation, and alignment tests. | Keep firmware, allocator, and interrupt invariants visible at the API boundary. In particular, `GlobalArena` requires fixed placement and serialized access, including from IRQ and signal handlers. Preserve the distinction between DECB interrupt masking and OS-9’s process and signal model. Document which traits and conversions each public type supports where that helps interoperability. [Critical sections](../../crates/coco-runtime/src/critical.rs) · [Arena safety contract](../../crates/coco-runtime/src/arena.rs) · [Rust API Guidelines on interoperability](https://rust-lang.github.io/api-guidelines/interoperability.html) |

## 3. Tiny Adventure review

**Library usage.** `File`, `Seek`, and `read_exact` fit the indexed scene and fixed-size image formats. The CSV variant parses one indexed record range at a time, with a 256-byte reader buffer. The packed `SCENES.DAT` path saves space in the music build. Reusing `coco_graphics::font::FONT_5X7` preserves the existing glyphs. The game’s Wobblemode path uses that font table directly. It owns its input loop and PMODE4/40 footer rather than driving them through `coco-console::Terminal` or `HdbDisplay`. That is consistent with a driver that needs to switch video modes and publish the footer at precise points in the field. [Scene readers](../../ports/tiny-adventure/game_wobble_console.rs) · [Footer publication](../../ports/tiny-adventure/game_wobble_console.rs)

Two issues deserve attention before extracting shared APIs:

- **The scene asset requirements diverge across build variants.** The shared story now includes `VAULT` at record 39. The builder looks up `SC39-WOBBLE.BIN` for the Wobblemode variants and `SC39.BIN` for the legacy SG24 variants. I found the Wobblemode asset and confirmed `SC39.BIN` is absent from the configured SG24 directory. The default `mixed` build therefore reaches a missing asset with those inputs. First make asset validation report the mode, record, and required filename before compilation. Qualify each advertised variant against its own asset set. [Build variant asset lookup](../../tools/build_tiny_adventure.py) · [VAULT asset](../../tiny_adventure/assets/SC39-WOBBLE.BIN)
- **Several format and memory assumptions are implicit.** The packed decoder indexes the two-byte health field directly, `VAULT` indexes its second option directly, and footer preparation writes into a 512-entry pointer table without checking the row count against that capacity. Generated inputs currently supply the expected structure. Make those invariants explicit at the generator and decoder boundaries. Measure peak heap before replacing temporary `String` and `Vec` allocations. The shipping profile has a 4 KiB heap. [Packed decoder](../../ports/tiny-adventure/game_wobble_console.rs) · [Footer table](../../ports/tiny-adventure/game_wobble_console.rs) · [VAULT handler](../../ports/tiny-adventure/game_wobble_console.rs) · [Build heap profile](../../tools/build_tiny_adventure.py)

## 4. C interop evaluation

`extern "C"` specifies a calling convention. In this tree it connects Rust to C, to assembly, and to Rust entry points that native code can call. Classifying a function by its definition and its linked object gives the following inventory for Tiny Adventure. [Rustonomicon on FFI](https://doc.rust-lang.org/nomicon/ffi.html) · Reviewed Goblin link map (`build/tiny-adventure-goblin-disk1-current/game/program.map` at the time)

| Boundary | Assessment |
|---|---|
| **Direct call to C** | `tiny_inflate` is the direct call into C in the reviewed game variants. The legacy `game.rs` and `game_wobble.rs` call it under `deflate`; on MC6809 its C decoder calls the assembly helpers `tiny_inflate_get` and `tiny_inflate_symbol`. The non-DEFLATE legacy path calls assembly `tiny_rle`. The current Wobblemode/PMODE4 Goblin build reads raw scene data, and its link map contains neither decoder. Legacy call site (`b4a0c47:ports/tiny-adventure/game.rs`) · Decoder (`b4a0c47:ports/tiny-adventure/inflate.c`) |
| **Indirect C in the current Goblin build** | Rust file operations reach `coco_std_open`, `coco_std_read`, `coco_std_seek`, and `coco_std_close`, backed by the DECB filesystem C code and banked transfer routines. The map also retains banked I/O wrappers, `coco_std_record_exit`, `coco_std_error_kind`, and the C implementations of the 16-bit atomic load and store helpers. The loader, firmware transitions, and several linked primitives, including `memcpy`, have assembly implementations. [DECB filesystem](../../runtime/std_decb_fs.c) · [Banked I/O](../../runtime/std_banked.c) · [Atomic helpers](../../runtime/core_atomics_decb.c) |
| **Assembly through the C ABI** | The stack trampoline, Wobblemode start/hold/blank/stop/tick, footer glyph and queue routines, and music start/stop use assembly. The standalone viewer also imports assembly for I/O transitions and frame selection. The exported `tiny_game_*` entry points are Rust definitions. The boot and opening narration routines are assembled separately and invoked through Disk BASIC. [Game declarations](../../ports/tiny-adventure/game_wobble_console.rs) · Viewer declarations (`b4a0c47:ports/tiny-adventure/viewer.rs`) · [Entry build](../../ports/tiny-adventure/build.rs) |

A pure Rust DEFLATE decoder is feasible. Port the bounded bit reader and Huffman decoder against the existing C oracle, retain output-backed LZ77 history, and compare valid inputs, malformed inputs, exact output bytes, stack high-water mark, linked size, and cycles. For filesystem code, Rust is a reasonable candidate for filename parsing and directory or granule-chain logic. Replacing the whole storage stack would carry more risk because the existing C code also coordinates descriptor state, buffered transfers, errors, and ROM-visible memory. Keep the transfer boundary while testing any Rust replacement above it. DEFLATE host tests (`b4a0c47:tools/test_tiny_adventure_deflate.py`) · DEFLATE target tests (`b4a0c47:tools/test_tiny_adventure_deflate_coco.py`)

## 5. Assembly refactoring feasibility

- **Move or consolidate ordinary logic first.** Scene decoding, word wrapping, viewport calculations, and palette selection are good Rust candidates. There is also duplicated CSV parsing and rendering orchestration across game variants. Extract shared code only after checking release size, stack, and heap for each affected executable. Legacy scene reader (`b4a0c47:ports/tiny-adventure/game.rs`) · Wobblemode scene reader (`b4a0c47:ports/tiny-adventure/game_wobble.rs`)
- **Encapsulate target entry and hardware control.** Keep stack switching, DP and CC preservation, interrupt return, and ROM/RAM switching behind narrow private entry points. Use documented `repr(C)` structures or documented byte layouts where data crosses the boundary. Keep raw pointer construction in the owner of the relevant memory region. `read_volatile` and `write_volatile` are appropriate for device accesses, but they do not establish ownership or guarantee cycle timing. [ABI contracts](../../docs/abi-runtime.md) · [Video ownership example](../../crates/coco-video/src/hdb.rs)
- **Keep the measured hot paths until a replacement earns its place.** For glyph stamping, copying, and decoding, compare the Rust candidate against the existing output, bytes, stack, and cycles. Keep the scanline switch and DAC write schedule in external `.S` for this toolchain. The target does not implement Rust `asm!`, and equivalent Rust source would still need verification of the exact generated instruction schedule. [Compiler limitations](../../docs/abi-runtime.md) · [Scanline kernel](../../ports/tiny-adventure/wobble_console.S)

## 6. Console and graphics examples

**Console.** `console-native` is the clearest starting example. A generic renderer feeds `Terminal`, `?` propagates errors, and the native entry point maps the result to a status word. The larger `console` example demonstrates document rendering, input backends, fonts, and a VSYNC hook. It also contains fixed memory addresses, test probes, loader state, and several feature combinations. Keep the small example as the teaching path and describe the larger one as an integration example, with its RAM and firmware assumptions documented by each platform entry. [Native console example](../../examples/console-native/src/lib.rs) · [Console integration example](../../examples/console-demo/src/lib.rs)

**Graphics.** `graphics-ram` shows direct typed drawing, and `graphics-embedded` demonstrates the ecosystem adapter. The current nine-mode `graphics-tour` and `circle-fonts` paths exercise a different part of the stack. They present host-generated mask runs through native painting kernels. The circle visible in `circle-fonts` is therefore evidence for asset painting and display, while `graphics-ram` directly exercises `Canvas::circle`. Label which path each example tests. Keep a small typed drawing example for lines, circles, clipping, and errors, and leave native ABI probes in the integration examples where their purpose is clear. [Graphics in RAM](../../examples/graphics-ram/src/lib.rs) · [Embedded graphics example](../../examples/graphics-embedded/src/lib.rs) · [Graphics tour](../../examples/graphics-tour/README.md) · [Circle and fonts demo](../../examples/circle-fonts/src/lib.rs)

## 7. Player integration

**A reusable player interface is feasible. Extract the controls and ownership boundary before attempting to share a scheduler.** Busca dos Tesouros uses a scanline IRQ mixer and explicitly coordinates access to the DAC. Tiny Adventure’s full player schedules samples inside the Wobblemode field, including the PMODE4 footer, scrolling, and transitions to disk I/O. Installing the Busca dos Tesouros IRQ routine into the game would change the scheduling model. The current Goblin MIDI render uses the DAC with a bowed-string wavetable and no PCM percussion. The opening narration is a separate PCM path. [Busca dos Tesouros mixer](../../../ebdt/CoCo/port/musica_irq.inc) · [Player controls](../../../ebdt/CoCo/port/musica_player.inc) · [Tiny Adventure music and narration](../../ports/tiny-adventure/music/README.md)

The smallest library-facing change would be an optional, allocation-free Rust interface for the existing start, pause, resume, and stop operations, with explicit ownership of the DAC and a selected timing driver. Keep score conversion on the host, preserve the current schedules, and leave the adapted GPL-3.0-only implementation in an explicitly optional component with its notices. Before exposing it, compare DAC write intervals and sample or phase traces across normal playback, scrolling, disk transitions, restart, and exit. Confirm that the raster pixel checks still pass with music enabled. [Tiny Adventure audio timing](../../ports/tiny-adventure/music_full.inc) · [License notice](../../ports/tiny-adventure/music/README.md) · [Raster and audio regression](../../tools/test_tiny_adventure_wobble_console_xroar.py)

## 8. Wobblemode support

**Wobblemode is already driven from Rust in Tiny Adventure. The field timing itself is implemented in assembly.** Simon Jonassen’s kernel alternates the SAM V2 switch at 70 and 71 HSYNC edges on NTSC, shifting the display by one scanline between phases. The standalone viewer presents the full 256×192 asset. The game takes source rows 48–191, displays them in the upper 144 lines, and uses the remaining 48 lines for its PMODE4/40 console. In the mixed driver, field phase, scanline alignment, footer publication, and audio share a single timing sequence. [Wobblemode write-up](../../../ebdt/CoCo/abertura/wobblemode-writeup-v7.pdf) · Full-frame viewer (`b4a0c47:ports/tiny-adventure/wobble_viewer.S`) · [Mixed driver](../../ports/tiny-adventure/wobble_console.S)

Expose the existing operation as a specialized `coco-video` presentation driver with exclusive SAM/PIA ownership and validated buffer geometry. A `Mode` value by itself cannot represent the per-field timing contract. Keep full-frame and split-screen behavior explicit. For a future pure Rust timing experiment, start with the standalone viewer and require disassembly and cycle checks, both field phases, and verified restoration of BASIC video state before trying the split-screen driver. The supplied Busca dos Tesouros source has distinct PAL timing. The current Goblin NTSC result does not qualify PAL or the CoCo 3 display path. [Mode definitions](../../crates/coco-graphics/src/mode.rs) · [Busca dos Tesouros PAL/NTSC timing](../../../ebdt/dist/documentacao/CoCo/port/ebdt_coco_completo.asm)

**Verification.** I ran the default host suites for all four libraries. They passed **76 tests and doctests**. The Tiny Adventure host smoke passed all **17 scene crops**. Using the existing Goblin build, a fresh XRoar run in Portuguese booted the swapped Disk 2 fixture. A separate raster-traced run in English verified both Wobblemode phases, footer pixels and scrolling, selected DAC transitions, and the handoff to Disk BASIC `DOS`. These runs establish behavior for the reviewed emulated configuration. Physical CoCo video and audio were outside this review. [Portuguese swap report](#portuguese-swap-report) · [English raster log](#english-raster-log)

### Preserved emulator evidence

These are the original review runs, not new validation of subsequent changes. The Portuguese run used the existing Goblin build and a swapped Disk 2 fixture; the English raster run verified the handoff to Disk BASIC `DOS`, without establishing that a production Disk 2 boots. Neither run qualifies physical hardware, PAL, or CoCo 3 video.

#### Portuguese swap report

Original path: `/tmp/rust6809-review-goblin/wobble-console-xroar-smoke.json`. The complete report is preserved here.

```json
{
  "status": "XROAR_PASS",
  "events": [
    {
      "tag": "LANGUAGE",
      "scene": null,
      "scroll": 0,
      "message": null
    },
    {
      "tag": "BEGINNING",
      "scene": 2,
      "scroll": 0,
      "message": null
    },
    {
      "tag": "BEGINNING",
      "scene": 2,
      "scroll": 0,
      "message": null
    },
    {
      "tag": "ENTRY",
      "scene": 4,
      "scroll": 0,
      "message": null
    },
    {
      "tag": "ENTRY",
      "scene": 4,
      "scroll": 1,
      "message": null
    },
    {
      "tag": "ENTRY",
      "scene": 4,
      "scroll": 0,
      "message": null
    },
    {
      "tag": "ENTRY",
      "scene": 4,
      "scroll": 2,
      "message": null
    },
    {
      "tag": "ENTRY",
      "scene": 4,
      "scroll": 0,
      "message": null
    },
    {
      "tag": "BACKPACK",
      "scene": 8,
      "scroll": 0,
      "message": null
    },
    {
      "tag": "LIGHT",
      "scene": 10,
      "scroll": 0,
      "message": null
    },
    {
      "tag": "RIGHT",
      "scene": 14,
      "scroll": 0,
      "message": null
    },
    {
      "tag": "EXAMINE",
      "scene": 17,
      "scroll": 0,
      "message": null
    },
    {
      "tag": "DAGGER",
      "scene": 21,
      "scroll": 0,
      "message": null
    },
    {
      "tag": "REVIEW",
      "scene": 24,
      "scroll": 0,
      "message": null
    },
    {
      "tag": "HAPPEN",
      "scene": 26,
      "scroll": 0,
      "message": null
    },
    {
      "tag": "STONE",
      "scene": 35,
      "scroll": 0,
      "message": null
    },
    {
      "tag": "CORPSE",
      "scene": 37,
      "scroll": 0,
      "message": null
    },
    {
      "tag": "VAULT",
      "scene": 39,
      "scroll": 0,
      "message": null
    },
    {
      "tag": "VAULT",
      "scene": 39,
      "scroll": 0,
      "message": null
    },
    {
      "tag": "VAULT",
      "scene": 39,
      "scroll": 3,
      "message": null
    },
    {
      "tag": "DISK2",
      "scene": 39,
      "scroll": 0,
      "message": null
    }
  ],
  "disk2_dos_handoff": true,
  "disk2_fixture_booted": true
}
```

#### English raster log

Original path: `/tmp/rust6809-review-rasters.log`. The complete log is preserved here, including the measured narration duration, DAC cadence, scroll checks, and DOS handoff.

```text
Title narration verified for 6.16 s
tiny_wobble_start
Narration-to-menu handoff stayed black
tiny_game_waiting
LANGUAGE RAM verified
LANGUAGE both raster fields and borders verified
tiny_wobble_scan_done
tiny_wobble_hold
Disk transition DAC fade verified at level 0
coco_std_seek
coco_std_seek
Loading preserves the previous scene
tiny_wobble_start
Disk transition DAC fade verified at level 0
tiny_game_waiting
BEGINNING RAM verified
12 footer DAC updates, one every 4 scanlines
Scene cadence 4 HS, longest sampled hold 2.16 ms
DAC waveform and phase across raster gaps verified
Music DAC waveform and four-HS cadence verified
tiny_wobble_scan_done
tiny_game_waiting
BEGINNING RAM verified
tiny_wobble_scan_done
tiny_wobble_scan_done
tiny_wobble_scan_done
tiny_wobble_scan_done
tiny_wobble_hold
Disk transition DAC fade verified at level 0
coco_std_seek
coco_std_seek
Loading preserves the previous scene
tiny_game_waiting
ENTRY RAM verified
Loading transitions verified across all fields
tiny_wobble_scan_done
tiny_game_waiting
Four DAC writes and oscillator phase during scrolling verified
tiny_wobble_scan_done
ENTRY RAM verified
tiny_wobble_scan_done
tiny_game_waiting
Four DAC writes and oscillator phase during scrolling verified
tiny_wobble_scan_done
ENTRY RAM verified
tiny_wobble_scan_done
tiny_game_waiting
Four DAC writes and oscillator phase during scrolling verified
tiny_wobble_scan_done
ENTRY RAM verified
tiny_wobble_scan_done
tiny_game_waiting
Four DAC writes and oscillator phase during scrolling verified
tiny_wobble_scan_done
ENTRY RAM verified
ENTRY both scroll directions verified across all fields
tiny_wobble_scan_done
tiny_wobble_hold
Disk transition DAC fade verified at level 48
coco_std_seek
coco_std_seek
Loading preserves the previous scene
tiny_game_waiting
BACKPACK RAM verified
tiny_wobble_scan_done
tiny_wobble_hold
Disk transition DAC fade verified at level 52
coco_std_seek
coco_std_seek
Loading preserves the previous scene
tiny_game_waiting
LIGHT RAM verified
tiny_wobble_scan_done
tiny_wobble_hold
Disk transition DAC fade verified at level 76
coco_std_seek
coco_std_seek
Loading preserves the previous scene
tiny_game_waiting
RIGHT RAM verified
tiny_wobble_scan_done
tiny_wobble_hold
Disk transition DAC fade verified at level 88
coco_std_seek
coco_std_seek
Loading preserves the previous scene
tiny_game_waiting
EXAMINE RAM verified
tiny_wobble_scan_done
tiny_wobble_hold
Disk transition DAC fade verified at level 116
coco_std_seek
coco_std_seek
Loading preserves the previous scene
tiny_game_waiting
DAGGER RAM verified
tiny_wobble_scan_done
tiny_wobble_hold
Disk transition DAC fade verified at level 96
coco_std_seek
coco_std_seek
Loading preserves the previous scene
tiny_game_waiting
REVIEW RAM verified
tiny_wobble_scan_done
tiny_game_waiting
Four DAC writes and oscillator phase during scrolling verified
tiny_wobble_scan_done
REVIEW RAM verified
tiny_wobble_scan_done
tiny_game_waiting
Four DAC writes and oscillator phase during scrolling verified
tiny_wobble_scan_done
REVIEW RAM verified
REVIEW scroll and right border verified
tiny_wobble_scan_done
tiny_wobble_hold
Disk transition DAC fade verified at level 44
coco_std_seek
coco_std_seek
Loading preserves the previous scene
tiny_game_waiting
HAPPEN RAM verified
tiny_wobble_scan_done
tiny_wobble_hold
Disk transition DAC fade verified at level 68
coco_std_seek
coco_std_seek
Loading preserves the previous scene
tiny_game_waiting
STONE RAM verified
tiny_wobble_scan_done
tiny_wobble_hold
Disk transition DAC fade verified at level 88
coco_std_seek
coco_std_seek
Loading preserves the previous scene
tiny_game_waiting
CORPSE RAM verified
tiny_wobble_scan_done
tiny_wobble_hold
Disk transition DAC fade verified at level 40
coco_std_seek
coco_std_seek
Loading preserves the previous scene
tiny_game_waiting
VAULT RAM verified
VAULT RAM verified
tiny_wobble_scan_done
tiny_game_waiting
Four DAC writes and oscillator phase during scrolling verified
tiny_wobble_scan_done
VAULT RAM verified
VAULT shows its options below the description
tiny_wobble_scan_done
tiny_game_waiting
tiny_wobble_scan_done
DISK2 RAM verified
tiny_wobble_scan_done
tiny_game_restored
std_banked_resume
VAULT confirmation handed off to Disk BASIC DOS in drive 0
```
