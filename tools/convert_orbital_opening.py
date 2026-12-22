#!/usr/bin/env python3
"""Convert the supplied Orbital Patrol cover to a two-field Wobblemode bitmap."""

import argparse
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
    footer = Image.new("L", (128, 48))
    ink = ImageDraw.Draw(footer)
    for y, label, size, color in (
        (3, "ORBITAL PATROL", 15, 85),
        (21, "PRESS FIRE OR SPACE", 8, 255),
        (31, "© 2026 MURILOQ", 8, 255),
        (41, "RUST-6809 AND AI", 7, 255),
    ):
        font = ImageFont.truetype("DejaVuSansMono-Bold.ttf", size)
        left, top, right, _ = ink.textbbox((0, 0), label, font=font)
        layer = Image.new("L", footer.size)
        ImageDraw.Draw(layer).text(((128-right+left)//2-left, y-top), label, font=font, fill=255)
        footer.paste(color, mask=layer.point(lambda pixel: 255 if pixel >= 120 else 0))
    pairs = np.asarray(footer, dtype=np.uint8) // 85
    packed = (pairs[:, 0::4] << 6) | (pairs[:, 1::4] << 4) | (pairs[:, 2::4] << 2) | pairs[:, 3::4]
    bitmap[144:] = packed
    args.output.write_bytes(bitmap.tobytes() + bytes(32))
    if args.preview:
        preview = Image.fromarray(converter['preview'](bitmap, book))
        palette = np.array([(0,0,0), (255,128,0), (0,128,255), (255,255,255)], dtype=np.uint8)
        preview.paste(Image.fromarray(np.repeat(palette[pairs], 2, axis=1)), (0, 144))
        preview.save(args.preview)


if __name__ == '__main__':
    main()
