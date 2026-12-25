#!/usr/bin/env python3
"""Encode the supplied full cover as a two-field NTSC Wobblemode image.

Uses the existing local EBDT converter and MC6847 character ROM. Run with
../ebdt/.venv/bin/python; no downloads or source image cropping.
"""
import argparse
import hashlib
import json
from pathlib import Path
from runpy import run_path
import numpy as np
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]
def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--ebdt', type=Path, default=ROOT.parent/'ebdt')
    parser.add_argument('--source', type=Path, default=ROOT/'examples/brickstorm/assets/brickstorm.webp')
    parser.add_argument('--output', type=Path, default=ROOT/'examples/brickstorm/generated/opening.bin')
    parser.add_argument('--preview', type=Path)
    args = parser.parse_args()
    directory = args.ebdt/'CoCo/abertura'
    converter = run_path(str(directory/'gerar_wobblemode.py'))
    book = converter['codebook']((directory/'mc6847-font.bin').read_bytes())
    with Image.open(args.source) as source:
        image = source.convert('RGB').resize((256,192),Image.Resampling.LANCZOS)
    bitmap = converter['encode'](np.asarray(image),book)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_bytes(bitmap.tobytes()+bytes([0x80])*32)
    metadata={'source':str(args.source.resolve().relative_to(ROOT)),
              'source_sha256':hashlib.sha256(args.source.read_bytes()).hexdigest(),
              'bitmap_sha256':hashlib.sha256(args.output.read_bytes()).hexdigest(),
              'dimensions':[256,192], 'guard_scanlines':1, 'crop':False}
    args.output.with_suffix('.json').write_text(json.dumps(metadata,indent=2)+'\n')
    if args.preview:
        Image.fromarray(converter['preview'](bitmap,book)).save(args.preview)
if __name__=='__main__': main()
