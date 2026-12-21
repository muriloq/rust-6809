[Português](../pt-BR/video.md) · [English](../en/video.md)

# coco-video

This library presents memory and configures devices. It does not implement drawing algorithms. `MemoryBuffer` is ordinary RAM without hardware access. `VideoMemory` lends slices tied to the owner's lifetime. `surface<M>` checks the mode and imports canonical bytes; `clear_surface<M>` initializes a new bitmap in the guard.

`DisplayConfig` contains `ColorSet::{Primary,Alternate}`. `set_color_set` switches the set where supported; it is not an RGB palette. Errors include closed state, unsupported mode, invalid buffer/address and OS-9 failures.

## HDB-DOS / Disk BASIC

`HdbDisplay::claim(mode, memory, previous, machine, config)` selects a reserved buffer. `present(surface, ...)` presents an already-drawn surface. Both are `unsafe`: the caller must own video exclusively, supply accurate previous state and reserve valid RAM outside the program, stacks and BASIC work areas.

The address must be aligned to 512 bytes, start at or above `$0400` and end at or below `$8000` under the current contract. SAM selection registers cannot be read to reconstruct old state automatically. `VideoState::BASIC` describes text at `$0400`.

CoCo 1/2 presents all nine modes. CoCo 3 must already be in compatibility mode; SG8/12/24 return `Unsupported`. Do not use firmware text output while graphics is active. `close` restores mode/configuration, not a saved copy of the old pixels. Drop attempts closure; use `close()` to observe errors.

## OS-9 / NitrOS-9

`Os9Display::open(file, mode, level, config)` is `unsafe` because it requires exclusive ownership of a VDG console, initial alpha state and no pre-existing graphics allocation. Kernel level is explicit. Use a dedicated path; do not assume stdout is a VDG device.

The library uses `SS.AlfaS`, `SS.DStat`, path options and driver allocation services. Applications do not directly write SAM/PIA. Level 2 mappings created by the session are tracked and released; pre-existing mappings are retained. Slices returned by the guard cannot outlive it.

If a palette change fails after reaching the driver, the hardware can be
partially reconfigured. The guard then denies framebuffer access. Call
`close` to attempt alpha-mode restoration and release mappings. Reopen
the display if cleanup succeeded. If `open` fails, cleanup is best effort.

The console qualification also boots a private Level 1 image that rejects
alternate bitmap palettes in the companion driver. It exercises a failed
display open and a failed palette change on an open display. Both tests
reopen the same console after cleanup.

| Configuration | Presentation |
|---|---|
| Existing VDG driver | Text, SG4 and PMODE 3/4 where services exist |
| CoCo 1/2 + Level 1 companion | PMODE 0–4 and SG4/8/12/24 |
| CoCo 3 + Level 2 companion | PMODE 0–4 and SG4; no extended SG |
| Window/serial without VDG mapping | Explicit error; simple runtime I/O remains available |

The existing driver allocates 6144 bytes even for smaller modes; Level 2 may require an 8 KiB logical block. `Surface<M>` size does not promise a smaller driver allocation. Window configurations can exhaust logical mapping space despite free physical RAM; tests use a dedicated VDG configuration.

## Optional companion

```sh
python3 tools/build_console_driver.py --output build/video-driver-l1
python3 tools/console_media.py --profile nitros9-l1 --output build/video-test-l1
python3 tools/console_media.py --profile nitros9-l2 --output build/video-test-l2
```

Tools generate private copies and preserve original sources/disks. They do not install system drivers. Use generated modules only in a compatible boot, retaining a backup of the original disk.

Private ABI probing uses GetStat `$CC`: X=`$4354`, Y=2. SetStat receives X=2/4/6 for SG8/12/24 or `$B003/$C004/$D005` for PMODE 0/1/2, with CSS in bit 3 of the high byte. Graphics memory must first be allocated by the driver. The companion requires an exclusive console and does not support terminal switching during use.

See the [HDB-DOS](../../examples/video-hdb/src/lib.rs), [OS-9](../../examples/video-os9/src/lib.rs) programs and [reference](api.md). The OS-9 example ends the surface borrow before closing the guard.

## OS-9 L2 viewer initialization

Initialize video with `Os9Display::open` before opening the second SCF path used by the keyboard. The driver must map an entire 8 KiB block in the system process logical address space; allocating the second path buffer first can prevent that mapping despite free physical RAM. The viewer keeps separate paths and restores each path option packet on closure.

Some CoVDG versions lose the `F$MapBlk` error byte: carry remains set, but B becomes zero. The bridge now converts this case to `E$Write` (245), preserving valid error codes. Activation failures therefore cannot appear as success followed by `E$NotRdy` in the next query.
