#!/usr/bin/env python3
"""Convert the supplied Orbital Patrol cover to a two-field Wobblemode bitmap."""

import argparse
from pathlib import Path
from runpy import run_path

import numpy as np
from PIL import Image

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
        image = source.convert('RGB').resize((256, 192), Image.Resampling.LANCZOS)
    bitmap = converter['encode'](np.asarray(image), book)
    # The alternate field reads one more row beyond the 192-line image.
    args.output.write_bytes(bitmap.tobytes() + bytes([0x80]) * 32)
    if args.preview:
        Image.fromarray(converter['preview'](bitmap, book)).save(args.preview)


if __name__ == '__main__':
    main()
