#!/usr/bin/env python3
"""Build a tiny bootable Disk 2 fixture for Tiny Adventure's disk-swap test."""
import argparse
from pathlib import Path

from ebdt_disk import disk_image, read_files


# Between the end of the DOS boot buffer and the BASIC stack/string area.
BOOT_MARKER_ADDRESS = 0x3900
BOOT_MARKER = b"G2"


def build_disk2_fixture(disk1: bytes) -> bytes:
    boot = read_files(disk1)["BOOT.SYS"]["data"]
    # Reuse Disk 1's DOS loader (which runs GOBLIN.BAS). The marker is
    # written after the message, so the test observes successful guest execution.
    launcher = (
        '10 CLS:PRINT "GOBLIN - DISK 2 SWAP TEST"\r'
        f'20 POKE {BOOT_MARKER_ADDRESS},{BOOT_MARKER[0]}:'
        f'POKE {BOOT_MARKER_ADDRESS + 1},{BOOT_MARKER[1]}\r'
    ).encode("ascii")
    return disk_image([("GOBLIN.BAS", 0, 255, launcher)], boot_track=boot)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("disk1", type=Path, help="bootable goblin.dsk")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.disk1.resolve() == args.output.resolve():
        parser.error("output must be a separate disk image")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(build_disk2_fixture(args.disk1.read_bytes()))


if __name__ == "__main__":
    main()
