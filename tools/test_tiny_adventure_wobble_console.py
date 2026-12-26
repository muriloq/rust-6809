#!/usr/bin/env python3
"""Check the Wobblemode/PMODE4 split build and its packed source scenes."""
import argparse
import json
from pathlib import Path

from ebdt_disk import read_files

ROOT = Path(__file__).resolve().parents[1]


def run(build: Path, assets: Path):
    manifest = json.loads((build / "manifest.json").read_text())
    assert manifest["display"] == (
        "144-line Wobblemode crop (source rows 48-191) + "
        "48-line PMODE4 40-column console footer"
    )
    assert manifest["compression"]["format"] == "raw-wobblemode"
    assert manifest["compression"]["container_header_bytes"] == 0
    assert manifest["image_staging_reserved_console_bytes"] == 1792
    disk_path = build / "goblin.dsk"
    if not disk_path.is_file():
        disk_path = build / "test.dsk"
    disk = read_files(disk_path.read_bytes())
    title = disk["TITLE.DAT"]["data"]
    if "VOICE.BIN" in disk:
        title = title[5:-5]
    assert title == (assets / "title-goblin-king-console-wobblemode.BIN").read_bytes()[5+48*32:-5]
    bundle = disk["WOBBLE.DAT"]["data"]
    upstream = json.loads((assets / "manifest.json").read_text())
    assert upstream["status"] == "VERIFIED" and upstream["count"] == 16
    assert len(manifest["images"]) == len(manifest["story_index"][0])
    for index, row in enumerate(manifest["images"]):
        source = (assets / row["source"]).read_bytes()[5:-5]
        crop = source[48 * 32:]
        start = index * 4608
        assert len(source) == 6144 and len(crop) == 4608
        assert row["bundle_offset"] == start and row["source_y"] == 48
        assert bundle[start:start + 4608] == crop

    app = (build / "source/src/main.rs").read_text()
    source = build / "source/src"
    controls = next((path.read_text() for path in
                     (source / "wobble.rs", source / "presentation.rs") if path.is_file()), app)
    driver = (build / "source/src/wobble_console.S").read_text()
    symbols = (build / "game/program.map").read_text(errors="replace")
    assert "FRAME:*mut u8=0x0fe0" in app
    assert "FOOTER:*mut u8=0x2200" in app
    assert "*4608" in app and "tiny_wobble_tick()" in controls
    footer_kernel = driver.split("tiny_wobble_to_pmode:", 1)[1].split("tiny_wobble_scan:", 1)[0]
    assert not any(("<$%02x" % address) in footer_kernel for address in range(0xc6, 0xd4)), (
        "the visible footer must keep the SAM base fixed"
    )
    assert "ora #$f0" in driver and "tiny_wobble_scan_done" in driver
    for symbol in ("tiny_wobble_tick", "tiny_wobble_scan_done", "tiny_wobble_stop"):
        assert symbol in symbols, f"missing linked symbol {symbol}"
    assert "tiny_footer_glyph" in symbols or "tiny_footer_row" in symbols
    assert "Wobblemode upper scene with PMODE4 40-column" in manifest["colors"]
    print(f"Tiny Adventure Wobblemode/PMODE4 host smoke: PASS ({len(manifest['images'])} source crops and split buffers)")


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--build", type=Path, default=ROOT / "build/goblin")
    parser.add_argument("--assets", type=Path, default=ROOT / "examples/goblin/assets")
    args = parser.parse_args()
    run(args.build.resolve(), args.assets.resolve())


if __name__ == "__main__":
    main()
