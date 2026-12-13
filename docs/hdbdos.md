# HDB-DOS and mini-IDE

This optional storage profile keeps the existing `.dsk` executable and native
DSKCON filesystem pipeline. It places logical 35-track RS-DOS volumes in a raw
IDE image and runs them through XRoar's Glenside IDE cartridge. The physical
target is a CoCo 1/2 with 64 KiB and mini-IDE, using its IDE LBA firmware bank.

```sh
python3 tools/setup_hdbdos.py
python3 tools/test_std.py --storage hdbdos --output build/std-ide --opt 0 2 --jobs 4
python3 tools/report_std.py build/std-ide --output build/std-ide-report.json
```

The default port is `$FF50`, sector offset zero, with four virtual volumes.
Use `--ide-base 0xff70` or `--sector-offset N` when required by the hardware and
installed firmware. The generated HDB-DOS 1.5 ROM and its manifest record both
settings. The firmware comes from the pinned Toolshed source and is assembled
for the original 6809. This does not flash or write any physical device.

The raw `.img` uses 512-byte physical sectors, with each logical 256-byte
RS-DOS sector in the first half. Each volume spans 630 physical sectors. A `.dsk`
alone is not a whole CF/IDE image. The image packager accepts up to 256 volumes;
the Rust filesystem currently accepts only selectors **0–3**, including
`"1:/NAME.BIN"` and `"NAME.BIN:1"`. Selectors beyond 3 fail with `InvalidInput`.
The additional execution test keeps files on units 0, 1 and 3 live together,
checks clone cursor sharing, and independently decodes every expected file.

For physical qualification with a fresh nonce:

```sh
python3 tools/qualify_coco_hardware.py build --output build/physical-ide-001 --miniide --emulator-smoke
```

This creates `miniide.img`, `hardware.dsk`, `hdblba.rom`, manifests and separate
host/XRoar results. Choose the firmware settings that match the actual mini-IDE.
With the installed ROM mapped, BASIC can inspect the offset and I/O port:

```basic
? PEEK(&HD938)*65536+PEEK(&HD939)*256+PEEK(&HD93A)
? PEEK(&HD93B)*256+PEEK(&HD93C)
```

Preserve the original image. After running `DRIVE ON`, `DRIVE 0`, `RUN"TEST"`
and typing `K` on the CoCo, retrieve the modified image using the hardware's
normal media tools. Extract its logical volume and verify the physical result:

```sh
python3 tools/hdbdos.py extract --image returned.img --disk returned.dsk --volume 0 --sector-offset 0
python3 tools/qualify_coco_hardware.py verify --build build/physical-ide-001 --disk returned.dsk --origin coco1-miniide
```

Verification requires the fresh nonce, all 257 data bytes, the CRC result and
the file written by BASIC after Rust returns. Emulator success does not change
the physical result from `NOT_RUN`. See [the hardware protocol](hardware-validation.md).

Transport conventions follow the [XRoar manual](https://www.6809.org.uk/xroar/doc/xroar.shtml)
(`ide`, `-load-hd0`, raw `.img` sectors). The mini-IDE hardware is described by
[its developer](https://amxprojects.com/?paged=3). This profile does not add
HDB-DOS features to the firmware installed in a user's device.
