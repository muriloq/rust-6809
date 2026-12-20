#!/usr/bin/env python3
"""XRoar smoke test for Wobble art with the PMODE4 40-column console."""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from coco import CoCo  # noqa: E402
from smoke import symbols  # noqa: E402
from std_disk_gate import prepare, release  # noqa: E402


def run(build: Path, output: Path):
    game = build / "game"
    labels = symbols(game / "program.map")
    output.mkdir(parents=True, exist_ok=True)
    disk = output / "test.dsk"
    disk.write_bytes(prepare((build / "test.dsk").read_bytes()))
    os.environ.setdefault("XROAR", str(ROOT / ".tools/xroar-input/bin/xroar"))

    with CoCo(disk, output / "xroar.log", "decb", pseudo_regs=True) as machine:
        remote = machine.remote
        remote.sock.settimeout(45)
        release(remote)
        remote.until(labels["std_banked_start"])
        remote.until(labels["tiny_game_waiting"])
        remote.until(labels["tiny_game_poll_key"])

        frame = remote.read(0x0E00, 6144)
        assert len(frame) == 6144
        assert all(value & 0x80 for value in frame[:4608]), "scene is not in the 144-line SG24 area"
        assert frame[4608:] != bytes(1536), "PMODE4 console footer is empty"
        assert remote.read(0x2629, 1) == b"\0", "image decode status is not success"
        regs = remote.registers()
        return_pc = int.from_bytes(remote.read(regs["s"], 2), "big")

        # Inject at the Rust key-result mailbox with raster IRQs masked so the
        # PIA scanner cannot overwrite it. This does not claim physical input.
        remote.set_register("cc", regs["cc"] | 0x50)
        remote.write(0x2601, b"Q")
        remote.breakpoint(return_pc)
        assert remote.command("c") == "S05"
        assert remote.registers()["pc"] == return_pc
        remote.until(labels["std_banked_resume"])
        text_page = remote.read(0x0400, 512)
        assert text_page == bytes([0x60]) * 512

    result = {
        "status": "XROAR_PASS",
        "display_bytes": len(frame),
        "wobble_art_lines": 144,
        "pmode4_console_lines": 48,
        "decode_status": 0,
        "exit_key": "Q (injected at Rust polling mailbox)",
        "returned_to_disk_basic": True,
        "pia_keyboard_scan": "compiled; live matrix input not simulated",
    }
    (output / "wobble-xroar-smoke.json").write_text(json.dumps(result, indent=2) + "\n")
    print("Tiny Adventure Wobble XRoar smoke: PASS (frame, field, exit, BASIC return)")


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    build = args.build.resolve()
    output = (args.output or build / "xroar-wobble-smoke").resolve()
    run(build, output)


if __name__ == "__main__":
    main()
