# CoCo 1/2 physical qualification

The selected physical target is a 64 KiB CoCo 1/2 with mini-IDE. Physical execution
has not occurred in this environment. Host/XRoar results are recorded separately.

```sh
python3 tools/qualify_coco_hardware.py build --output build/physical-run-001 --miniide --emulator-smoke
```

This creates a fresh `hardware.dsk` logical RS-DOS volume and a `hardware.json`
manifest with a new nonce, source hashes, compiler pins and sysroot fingerprint.
The `.dsk` is a logical floppy/virtual volume, not a whole IDE/CF device image.
The command also creates `miniide.img` with the volume in virtual unit 0 and
an IDE LBA ROM. Its port and sector offset must match the installed firmware;
see [HDB-DOS packaging and extraction](hdbdos.md). Do not substitute DriveWire firmware
for the mini-IDE's IDE LBA firmware.

On the CoCo, start from the fresh image, select virtual unit 0 and `RUN"TEST"`.
Type `K` when prompted. The Rust body checks the known CRC-16/CCITT-FALSE vector
(`123456789` -> `$29B1`), writes and reads every byte of a 257-byte RAM/file pattern,
and creates `HWRESULT.BIN` with the build nonce and computed result. It prints
`PASS HARDWARE CRC=29B1`.

After Rust returns, the BASIC adapter creates `HWRET.BIN` with that nonce. This
also exercises BASIC filesystem I/O after the native filesystem writes and the
ROM/RAM trampoline. The completion watchpoint is after BASIC closes that file.
A Rust result without the BASIC marker is insufficient. The exact same source
and result bytes are checked by the host and optional XRoar smoke paths.

Export the returned virtual volume as a `.dsk`, then:

```sh
python3 tools/qualify_coco_hardware.py verify --build build/physical-run-001 --disk returned.dsk --origin coco2-miniide
```

The checker verifies every file byte, CRC, nonce and post-EXEC marker. Keep the
original and returned images, manifest, observed BASIC prompt and the hardware/
firmware identification. Always prepare a fresh nonce/image for each physical
qualification; this avoids accepting old result files from a previous run.
`--origin` records the supplied execution origin, not an automatic hardware
identification. The optional emulator smoke never changes `physical_execution`
from `NOT_RUN`.
