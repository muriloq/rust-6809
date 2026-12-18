[Português](../pt-BR/all-ram.md) · [English](../en/all-ram.md)

# Returning all-RAM applications

The `hdbdos-64k` launch profile runs a CoCo 1/2 with 64 KiB RAM in all-RAM mode while preserving HDB-DOS/Disk BASIC workspace. ROM stays unmapped during application execution. Disk, stream and supported firmware calls briefly map ROM through low-RAM gates. Normal return and `coco_runtime::process::exit` restore ROM and the original BASIC stack, direct page and IRQ/FIRQ masks. Destructors do not run on process exit: flush and close resources first.

```sh
python3 tools/cargo_coco.py --manifest-path examples/all-ram/Cargo.toml --target decb --all-ram --release --output build/all-ram-demo
python3 tools/cargo_coco.py --manifest-path examples/all-ram/Cargo.toml --target decb --memory-profile hdbdos-64k --release --features cache6 --output build/all-ram-demo6
```

Mount the resulting `test.dsk` in Disk BASIC, or put it in an HDB-DOS virtual drive, and `RUN"TEST"`. See [HDB-DOS packaging](../hdbdos.md). The example prints `ALL-RAM SWAP OK` and returns to BASIC. It creates `RUST.SWP`; to run it again use a fresh disk or explicitly remove that example file with `KILL"RUST.SWP"`. Creation never truncates an existing file.

## Memory budget

All-RAM mode changes the mapping; it does not provide a free 65536-byte allocation. The hardware I/O area, firmware RAM, screen, loader, stack and direct page need reservations.

| Profile | Direct page | Code/data/BSS/static heap region | Budget |
|---|---|---|---:|
| `--all-ram` | `$2700–$27FF`, DP=`$27` | `$2800–$FDFF` | 54784 bytes = 53.5 KiB |
| `--all-ram --console-buffer` | `$3F00–$3FFF`, DP=`$3F` | `$4000–$FDFF` | 48640 bytes = 47.5 KiB |

With reserved console buffers, the framebuffer is `$0E00–$25FF` (6144 bytes) and the retained canvas is `$2600–$37FF` (4608 bytes). These are separate from the 47.5 KiB region. Without that flag, do not assume these addresses are free: BASIC's live program uses low RAM. RAM cache data, cache metadata and allocator arenas placed in BSS consume the application's budget. Stack storage is separate in low RAM.

`memory-layout.json` records the selected reservations, linked application end, unassigned application bytes and low ROM-gate end. Unassigned bytes are not an automatically configured allocator. Linker assertions reject BSS beyond `$FE00` or ROM-call code at/above `$8000`. The top `$FE00–$FFFF` stays reserved by this conservative profile.

## Loader and service calls

The launcher loads `BANK.BIN`, then reads `PROGRAM.DAT` in 256-byte random-access records. A small assembly gate selects RAM, copies each record, and restores ROM before returning to BASIC. After closing the loader file, the entry trampoline selects RAM and the existing CRT initializes BSS and calls the Rust entry. The original DECB binary remains in the build directory. The [SAM register reference](https://lomont.org/software/misc/coco/Lomont_CoCoHardware.pdf) documents the hardware mapping registers.

Switching ROM on hides application RAM at `$8000` and above. Gates, their active stack and required libc helpers stay below `$8000`. Disk/stream transfers use a 256-byte bounce buffer; keyboard, joystick and BASIC float calls use wrappers with low-memory request storage. Calls return to RAM mode before touching upper application buffers or returning to upper code. Merely writing `$FFDE` from arbitrary upper code is not a valid ROM call. Another ROM service needs its own reviewed wrapper and parameter handling; an arbitrary upper-RAM Rust closure cannot execute with ROM mapped.

Supported here: runtime streams/files, native console, bitmap console/video with reserved buffers, keyboard polling, joysticks and BASIC math. `Firmware::claim` and ROM signature checks use bank-aware validation. Rust dependencies receive `cfg(coco_all_ram)` from the build driver; do not set it manually with a different loader.

IRQ/FIRQ remain masked during application execution. The existing BASIC-compatible interrupt installers return `UnsupportedSource` in this profile. This profile does not install a native all-RAM interrupt backend; external NMI sources are outside its contract. Firmware and filesystem services require exclusive application use and must not be called from interrupt handlers. Preserve low firmware workspace and close all application files before returning to BASIC.

## Ordinary std applications

The std path already defaults to all-RAM; it now shares the staging and bank-aware native wrappers with Cargo/no_std:

```sh
python3 tools/build_std.py --platform decb --output build/std-all-ram
python3 tools/cargo_std.py --manifest-path examples/std-hello/Cargo.toml --sysroot build/std-all-ram/sysroot --release --output build/std-all-ram-hello
```

This is a bare-machine BASIC launch profile. Passing `--all-ram` with `--target os9` or `--target rom` is rejected. OS-9 manages its own process mappings. Current qualification uses a 64 KiB CoCo 1/2 in XRoar; it is not physical-hardware or CoCo 3 qualification.

## Verification

```sh
python3 tools/test_all_ram.py --output build/all-ram-check
```

Fresh private images test Disk BASIC and HDB-DOS separately. The suite checks upper initialized bytes before execution, code execution above `$8000`, zeroed upper BSS, 40/96 KiB files with 6/8 KiB RAM caches, including offsets above 65535, every persisted file byte, BASIC launcher preservation, stack/DP/mask restoration and real H/L/Q panning keys in the 51-column viewer. The normal application artifacts remain unchanged. These checks also run in the CI smoke/full gates.

See [disk-backed storage](swap.md) and the [complete source](../../examples/all-ram/src/lib.rs).
