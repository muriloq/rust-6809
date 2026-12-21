# Goblin on the CoCo

Goblin is the narrated CoCo 1/2 port of [Tiny Adventure](https://github.com/emicastro/tiny_adventure).
Run `goblin.dsk` on an NTSC 64 KiB CoCo with Disk BASIC 1.1. Mount it in drive 0
and enter `DOS` or `RUN"GOBLIN"`. XRoar can start the disk directly with
`xroar -run goblin.dsk`.

Choose Portuguese or English at the title. Number keys select options, and
the arrow keys scroll. At a death ending, **0** restarts and **1** returns to
BASIC. At VAULT, **0** opens the Disk 2 prompt. Swap the disk in drive 0 and
press Enter to boot it with `DOS`. **1** returns to BASIC.

## Build and verify

From the repository root, with the pinned MC6809 toolchain, LWASM, FFmpeg,
and the adjacent EBDT checkout available:

```sh
python3 tools/build_tiny_adventure.py --output build/goblin
python3 tools/test_tiny_adventure_index.py
python3 tools/test_tiny_adventure_wobble_console.py --build build/goblin
python3 tools/build_goblin_disk2_fixture.py build/goblin/goblin.dsk build/goblin/disk2-test.dsk
python3 tools/test_tiny_adventure_wobble_console_xroar.py --build build/goblin \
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

## Release inputs

The builder packs the English and Portuguese story CSVs into `SCENES.DAT`.
It takes rows 48–191 of each scene's 256×192 DECB image and stores them in
`WOBBLE.DAT`. The raster displays the crop over a 48-line PMODE4 footer
with 40 text columns. The opening title uses the distinct console crop
packaged as `TITLE.DAT`. VAULT uses `SC39-WOBBLE.BIN`, sourced from
`originals/vault-blue-tunic.png`. See the [artwork notes](../../tiny_adventure/assets/README.txt)
and [music and narration notes](music/README.md).

Older ports and experiments are available in Git history.
