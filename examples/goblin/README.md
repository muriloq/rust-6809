# Goblin on the CoCo

Goblin is the narrated CoCo 1/2 port of [Tiny Adventure](https://github.com/emicastro/tiny_adventure).
Run `goblin.dsk` on an NTSC 64 KiB CoCo with Disk BASIC 1.1. Mount it in drive 0
and enter `DOS` or `RUN"GOBLIN"`. XRoar can start the disk directly with
`xroar -run goblin.dsk`.

Choose Portuguese or English at the title. Numbered choices start at **1**,
and the arrow keys scroll. At a death ending, **1** replays the narrated
opening and **2** returns to BASIC. At VAULT, **1** opens the Disk 2 prompt.
Swap the disk in drive 0 and press **1** or **Enter** to boot it with `DOS`.
Press **2** to return to BASIC.

## Build and verify

The default release is `build/goblin/goblin.dsk`. Both Goblin smoke tests
use `build/goblin` by default.

The default release plays the full bowed-string score and uses the 7.85 kHz
opening narration. Its disk SHA-256 is
`a2c856b6769699d76d57ce41e65557939be90898b1724896a3f676956ccd0c74`.
The previous 3.93 kHz build is reproducible with `--no-wide-voice` and has
disk SHA-256 `61eac2c8b73cf2191d9f8c3bd954e0cad7796f73ed294626fd37a55713457bb2`.

From the repository root, with the pinned MC6809 toolchain, LWASM, FFmpeg,
and the adjacent EBDT checkout available:

```sh
python3 tools/build_tiny_adventure.py
python3 tools/test_tiny_adventure_index.py
python3 tools/test_tiny_adventure_wobble_console.py
python3 tools/build_goblin_disk2_fixture.py build/goblin/goblin.dsk build/goblin/disk2-test.dsk
python3 tools/test_tiny_adventure_wobble_console_xroar.py \
  --language pt-BR --disk2-fixture build/goblin/disk2-test.dsk
```

The output directory must be new. Use `--ebdt-music` for an EBDT checkout
elsewhere and `--ffmpeg` for a specific encoder. The builder first checks PATH,
then checks the retained local FFmpeg under `build/goblin-voice-tools`.
The default sysroot uses 4 KiB of heap, all-RAM Disk BASIC and minimal panic
reporting. The builder can generate that sysroot if it is absent.

For pixel and audio checks, select an [XRoar build with raster tracing](../../patches/xroar-tiny-adventure-raster.patch):

```sh
XROAR="$PWD/build/tiny-adventure-raster-trace/build/src/xroar" \
  python3 tools/test_tiny_adventure_wobble_console_xroar.py --build build/goblin \
  --disk2 --raster-trace build/goblin/fields.bin
```

The raster check covers both Wobblemode fields, footer pixels, scrolling and
selected DAC timings. The Disk 2 fixture checks the disk swap and boot path.

### Compare a candidate with the standard disk

Build into a separate directory so the current disk and its link map stay
available as the baseline:

```sh
python3 tools/build_tiny_adventure.py --output build/goblin-candidate
python3 tools/test_goblin_ab.py \
  --baseline build/goblin --candidate build/goblin-candidate \
  --output build/goblin-comparison
```

The test checks that the packaged voice, graphics, story and boot data match.
Each disk runs the same XRoar routes for the two raster phases, footer
scrolling, a full music loop, restart with narration, and the Portuguese Disk
2 handoff. The report includes linked section sizes and the observed peak
heap and stack on the restart and Disk 2 routes. Raw raster captures are kept
on failure. Pass `--keep-traces` to retain them on success as well. The
comparison writes a JSON report and leaves both input builds available.

### Memory and error paths

Enable input and instruction-boundary stack observation in the same local emulator:

```sh
python3 tools/setup_stack_profiler.py --with-input --source .sources/xroar
python3 tools/test_tiny_adventure_wobble_console_xroar.py --build build/goblin \
  --resources --output build/goblin/measure-en
python3 tools/test_tiny_adventure_wobble_console_xroar.py --build build/goblin \
  --resources --terminal --output build/goblin/measure-restart
```

The release at `caf4254` peaked at 2,288 bytes of the 4,096-byte Rust heap
on the English VAULT route, 2,096 bytes on the Portuguese Disk 2 route,
and 912 bytes on English restart. All three reached the same 973-byte
game-stack peak, left no live Rust allocations on return and recorded
zero allocation failures. The stack measurement starts at the Rust game
entry and stops before the trampoline restores BASIC's stack. Heap peaks
count 16-byte arena blocks. They exclude firmware storage and narration.

The story error tests damage only the emulator's private disk copy. Both
show an error menu and verify Disk BASIC continues after **2**:

```sh
python3 tools/test_tiny_adventure_wobble_console_xroar.py --build build/goblin \
  --story-fault missing --output build/goblin/check-missing
python3 tools/test_tiny_adventure_wobble_console_xroar.py --build build/goblin \
  --story-fault truncated --output build/goblin/check-truncated
```

## Release inputs

The scene and title artwork, original MIDI, narration and bilingual story
CSVs are in [assets/](assets/).

The builder packs the English and Portuguese story CSVs into `SCENES.DAT`.
It takes rows 48–191 of each scene's 256×192 DECB image and stores them in
`WOBBLE.DAT`. The raster displays the crop over a 48-line PMODE4 footer
with 40 text columns. `coco_video::wobble::WobbleDisplay` owns the SAM,
keyboard PIA and DAC together. Holding a field pauses the player before disk
I/O, and publishing a new field lets the native raster resume audio on
schedule. The `coco-console` document and PMODE4 row routines prepare the
footer. Goblin owns the row cache and the scene/menu text. The opening title
uses the distinct console crop
packaged as `TITLE.DAT`. VAULT uses `SC39-WOBBLE.BIN`, sourced from
`originals/vault-blue-tunic.png`. See the [artwork notes](assets/README.txt)
and [music and narration notes](music/README.md).

Older ports and experiments are available in Git history.
