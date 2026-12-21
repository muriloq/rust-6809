#!/usr/bin/env python3
"""Validate original full-frame Wobblemode assets and standalone viewer DSK."""
import argparse
import hashlib
import json
from pathlib import Path

from ebdt_disk import read_files

ROOT = Path(__file__).resolve().parents[1]


def run(build: Path, assets: Path):
    manifest = json.loads((build / "manifest.json").read_text())
    assert manifest["display"] == "full-frame Wobblemode 256x192; no console overlay"
    assert manifest["compression"]["format"] == "raw-wobblemode"
    disk = read_files((build / "test.dsk").read_bytes())
    assert b"10 PCLEAR 1\r" in disk["TEST.BAS"]["data"]
    assert b"20 CLEAR 200,&H23DF\r" in disk["TEST.BAS"]["data"], "BASIC string heap overlaps back framebuffer"
    assert manifest["basic_string_top"] == 0x23df
    upstream = json.loads((assets / "manifest.json").read_text())
    assert upstream["status"] == "VERIFIED" and upstream["mode"] == "Wobblemode"
    assert upstream["count"] == len(upstream["images"])
    expected = [(entry["tag"], entry["image"]) for entry in manifest["story_index"][0]]
    assert [(image["tag"], image["record"]) for image in manifest["images"]] == expected
    for original in upstream["images"]:
        data = (assets / "originals" / original["source"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == original["source_sha256"]
    for row in manifest["images"]:
        assert row["source"] == f"SC{row['record']:02}-WOBBLE.BIN"
        data = disk[row["disk"]]["data"]
        if row["disk"] == "WOBBLE.DAT":
            start = row["bundle_offset"]
            data = data[start:start + 6144]
        original = (assets / row["source"]).read_bytes()[5:-5]
        assert len(data) == len(original) == 6144
        assert data == original and hashlib.sha256(data).hexdigest() == row["sha256"]

    app = (build / "source/src/main.rs").read_text()
    driver = (build / "source/src/wobble_viewer.S").read_text()
    stack_entry = (build / "source/build.rs").read_text()
    symbols = (build / "game/program.map").read_text(errors="replace")
    assert "STORY_INDEX[tag_index].options.get" in app and "b @ b'0'..=b'9'" in app
    assert "StoryEntry{tag:" in (build / "source/src/story_index.rs").read_text()
    assert "tiny_wobble_start" in app and "tiny_wobble_tick" in app and "tiny_wobble_scan" in driver
    assert "tiny_wobble_io_begin" in app and "tiny_wobble_io_end" in app
    assert "FRAME_A: *mut u8 = 0x81e0" in app and "FRAME_B: *mut u8 = 0x99e0" in app
    assert "tiny_wobble_select_frame_a" in app and "tiny_wobble_select_frame_b" in app
    assert "let offset = (index as u32) * 6144" in app, "large scene offsets must not wrap in 16-bit usize"
    assert "6144" in app and '"WOBBLE.DAT"' in app and "SeekFrom::Start" in app
    assert "tiny_wobble_start" in symbols and "tiny_wobble_tick" in symbols
    assert "tiny_game_waiting" in symbols and "tiny_game_run" in symbols
    assert "tiny_footer" not in symbols and "PMODE4" not in driver
    assert "tiny_wobble_delay" in driver and "eora #1" in driver and "sync" in driver
    assert "tfr a,b" in driver, "Rust u8 ABI returns in B, not A"
    assert "tiny_wobble_io_begin:" in driver and "tiny_wobble_io_end:" in driver
    assert "tiny_wobble_apply_frame_a:" in driver and "tiny_wobble_apply_frame_b:" in driver
    assert "sts tiny_game_saved_s" in stack_entry and "lds tiny_game_saved_s" in stack_entry
    assert "tiny_game_returned:" in stack_entry
    stop = driver.split("tiny_wobble_stop:", 1)[1].split("tiny_wobble_io_begin:", 1)[0]
    assert all(f"clr <$c{x}" in stop for x in ("0", "2", "4", "6", "8", "a", "c", "e"))
    assert "sta <$c9" in stop and "tiny_wobble_saved_pia" in stop
    assert "tiny_wobble_saved_ca" in stop and "tiny_wobble_saved_cb" in stop
    assert "andcc #$af" in stop, "Disk BASIC IRQ/FIRQ state is not restored on exit"
    assert "clr <$c4" in driver and "sta <$c5" in driver and "sta <$01" in driver
    print(f"Tiny Adventure full-frame Wobblemode viewer host smoke: PASS ({len(expected)} scenes, full payloads, CSV choice path)")


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--assets", type=Path, default=ROOT / "tiny_adventure/assets")
    args = parser.parse_args()
    run(args.build.resolve(), args.assets.resolve())


if __name__ == "__main__":
    main()
