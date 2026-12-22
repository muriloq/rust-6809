#!/usr/bin/env python3
"""Convert the supplied Orbital Patrol cover to a two-field Wobblemode bitmap."""

import argparse
import re
from pathlib import Path
from runpy import run_path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'examples/sprites/orbital-patrol-opening.webp'
OUTPUT = ROOT / 'examples/orbital-patrol/generated/opening.bin'


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--source', type=Path, default=SOURCE)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    parser.add_argument('--ebdt', type=Path, default=ROOT.parent / 'ebdt')
    parser.add_argument('--preview', type=Path)
    args = parser.parse_args()
    directory = args.ebdt / 'CoCo/abertura'
    converter = run_path(str(directory / 'gerar_wobblemode.py'))
    book = converter['codebook']((directory / 'mc6847-font.bin').read_bytes())
    with Image.open(args.source) as source:
        width, height = source.size
        scene = source.convert("RGB").crop((0, height // 4, width, height))
        scene = scene.resize((256, 144), Image.Resampling.LANCZOS)
    image = Image.new("RGB", (256, 192))
    image.paste(scene)
    bitmap = converter['encode'](np.asarray(image), book)
    # The 40-column console uses these same 5x7 glyph rows at six
    # physical pixels per cell. The orange heading uses artifact pairs.
    font_source = (ROOT / 'crates/coco-graphics/src/font.rs').read_text()
    table = font_source.split('const ASCII_5X8:', 1)[1].split('= [', 1)[1].split('];', 1)[0]
    glyphs = bytes(int(value, 16) for value in re.findall(r'0x[0-9a-fA-F]{2}', table))
    assert len(glyphs) == 768
    copyright_glyph = [0x70, 0x88, 0xb8, 0xa8, 0xb8, 0x88, 0x70]
    heading = Image.new("L", (128, 48))
    ink = ImageDraw.Draw(heading)
    font = ImageFont.truetype("DejaVuSansMono-Bold.ttf", 13)
    title = "ORBITAL PATROL"
    left, top, right, _ = ink.textbbox((0, 0), title, font=font)
    ink.text(((128-right+left)//2-left, 3-top), title, font=font, fill=255)
    orange = np.asarray(heading) >= 120
    physical = np.zeros((48, 256), dtype=np.uint8)
    physical[:, 1::2] = orange
    for y, label in ((21, "PRESS FIRE OR SPACE"), (31, "© 2026 MURILOQ"), (40, "RUST-6809 AND AI")):
        x = 8 + 6 * ((40 - len(label)) // 2)
        for char in label:
            start = (ord(char) - 32) * 8
            rows = copyright_glyph if char == '©' else glyphs[start:start+7]
            for dy, row in enumerate(rows):
                for dx in range(5):
                    physical[y+dy, x+dx] = (row >> (7-dx)) & 1
            x += 6
    bitmap[144:] = np.packbits(physical, axis=1)
    # The seam and final row are blank semigraphics. The first cell
    # of each other row also starts in semigraphics during the strobe.
    assert not physical[:, :8].any()
    bitmap[144:, 0] = 0x80
    bitmap[[144, 145, 191], :] = 0x80
    args.output.write_bytes(bitmap.tobytes() + bytes(32))
    if args.preview:
        preview = Image.fromarray(converter['preview'](bitmap, book))
        footer = np.repeat((physical * 255)[:, :, None], 3, axis=2)
        footer[np.repeat(orange, 2, axis=1)] = (255, 128, 0)
        preview.paste(Image.fromarray(footer), (0, 144))
        preview.save(args.preview)


if __name__ == '__main__':
    main()
