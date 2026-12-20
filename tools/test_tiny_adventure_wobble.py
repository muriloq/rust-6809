#!/usr/bin/env python3
"""Host-side asset, PMODE4 console, and Wobble-raster smoke checks."""
import argparse
import hashlib
import json
from pathlib import Path

from ebdt_disk import read_files
from tiny_adventure_images import decode_image

ROOT = Path(__file__).resolve().parents[1]
IMAGE_BYTES = 32 * 144


def run(build: Path, images: Path | None):
    manifest = json.loads((build / "manifest.json").read_text())
    assert "PMODE4 40-column console" in manifest["display"]
    disk = read_files((build / "test.dsk").read_bytes())
    assert len(manifest["images"]) == 16
    compression = manifest["compression"]["format"]
    suffix = ".RLE" if compression == "rle" else ".SGZ"
    checked = []
    for record in manifest["images"]:
        assert record["display"] == "wobble"
        name = f"SC{record['record']:02}{suffix}"
        raw = decode_image(disk[name]["data"], compression, IMAGE_BYTES)
        source = (images / record["source"]).read_bytes() if images else None
        if source is not None:
            assert len(source) == 6154 and source[:5] == b"\0\x18\0\x0e\0"
            assert raw == source[5:-5][48 * 32:], f"144-line scene mismatch: {name}"
        assert len(raw) == IMAGE_BYTES
        assert hashlib.sha256(raw).hexdigest() == record["sha256"]
        checked.append(dict(name=name, bytes=len(raw), stored=len(disk[name]["data"])))

    app = (build / "source/src/main.rs").read_text()
    assert "const WIDTH:usize=40;" in app and "const HEIGHT:usize=4;" in app
    assert "FONT_5X7" in app and "tiny_footer_glyph" in app and "tiny_footer_pointers" in app
    driver = (build / "source/src/wobble.S").read_text()
    program_map = (build / "game/program.map").read_text(errors="replace")
    assert "tiny_raster_irq" in program_map and "tiny_footer_glyph" in program_map
    assert "tiny_raster_irq" in driver and "tiny_raster_after_pmode" in driver
    # The SAM V2 split ends before the 48-line PMODE4 footer.
    irq = driver.split("tiny_raster_irq:", 1)[1].split("tiny_raster_after_pmode:", 1)[0]
    assert "sta <$c5" in irq
    assert "sta <$c3" in irq and "clr <$c4" in irq
    assert "clr <$c2" in irq and "ldb #112" in irq and "ldb #30" in irq and "ldb #36" in irq
    v2_set = irq.index("sta <$c5")
    v2_clear = irq.index("clr <$c4", v2_set)
    v1_clear = irq.index("clr <$c2", v2_clear)
    assert v2_set < v2_clear < v1_clear
    assert "tiny_wobble_hs2_high" not in driver
    assert "0x0e00 as*mut u8,4608" in app
    assert "coco-console" in (build / "source/Cargo.toml").read_text()

    result = dict(status="HOST_PASS", emulator="NOT_RUN",
                  display="144-line Wobble image + 48-line PMODE4 40-column console",
                  upstream_source_assets="CHECKED" if images else "UNAVAILABLE; validated disk payload SHA-256",
                  scenes=checked, console_columns=40, console_rows=4)
    (build / "wobble-host-smoke.json").write_text(json.dumps(result, indent=2) + "\n")
    print("Tiny Adventure Wobble host smoke: PASS (144-line art, PMODE4 40-column console)")


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--images", type=Path, default=Path(
        "/mnt/c/Users/mqueiroz/OneDrive - NVIDIA Corporation/Área de Trabalho/rust-tiny-adventure/SG24"))
    args = parser.parse_args()
    images = args.images.resolve()
    run(args.build.resolve(), images if images.is_dir() else None)


if __name__ == "__main__":
    main()
