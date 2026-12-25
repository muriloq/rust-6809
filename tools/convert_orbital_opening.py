#!/usr/bin/env python3
"""Convert the supplied Orbital Patrol cover to a two-field Wobblemode bitmap."""

import argparse
import re
from pathlib import Path
from runpy import run_path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'examples/orbital-patrol/assets/orbital-patrol-opening.webp'
OUTPUT = ROOT / 'examples/orbital-patrol/generated/opening.bin'


def footer(bitmap):
    """Use phase-independent SG cells so the footer never needs an A/G strobe."""
    font_source = (ROOT / 'crates/coco-graphics/src/font.rs').read_text()
    font = font_source.split('const fn small_upper()', 1)[1]
    glyphs = {' ': [0]*5, '-': [0,0,7,0,0], '©': [7,4,4,4,7], '&': [2,5,2,5,3]}
    for name, characters in (('letters', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'), ('digits', '0123456789')):
        data = font.split(f'let {name}:', 1)[1].split('=[', 1)[1].split('];', 1)[0]
        rows = [list(map(int, re.findall(r'\d+', group))) for group in re.findall(r'\[([^\]]+)\]', data)]
        assert len(rows) == len(characters) and all(len(row) == 5 for row in rows)
        glyphs.update(zip(characters, rows, strict=True))

    bitmap[144:] = 0x80
    for y, height, color, text in (
        (146, 10, 7, 'ORBITAL PATROL'),
        (158, 7, 4, 'PRESS FIRE'),
        (166, 7, 4, 'OR SPACE'),
        (174, 7, 4, '© 2026 MURILOQ'),
        (183, 7, 4, 'RUST-6809 & AI'),
    ):
        cells = []
        for character in text:
            rows = glyphs[character]
            used = 0
            for dots in rows:
                used |= dots
            shift = next((bit for bit in range(3) if used & (1 << bit)), 0)
            cells.append(([dots >> shift for dots in rows], (used >> shift).bit_length() or 2))
        width = sum(columns + 1 for _, columns in cells) - 1
        left = (64 - width) // 2
        assert left >= 4 and left + width <= 60, text
        for rows, columns in cells:
            for dy in range(height):
                dots = rows[dy*5//height]
                for dx in range(columns):
                    if dots & (1 << (columns - dx - 1)):
                        x = left + dx
                        # Mirror the two occupancy bits into both cell halves.
                        bitmap[y+dy, x//2] |= (color << 4) | (5 if x & 1 else 10)
            left += columns + 1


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
    footer(bitmap)
    args.output.write_bytes(bitmap.tobytes() + bytes([0x80])*32)
    if args.preview:
        Image.fromarray(converter['preview'](bitmap, book)).save(args.preview)


if __name__ == '__main__':
    main()
