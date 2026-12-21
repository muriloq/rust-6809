"""Convert the supplied Tiny Adventure PNGs with the existing EBDT encoder."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import time

import numpy as np
from PIL import Image, ImageOps

SOURCE = Path(__file__).resolve().parent / 'originals'
CONVERTER = SOURCE.parents[3] / 'ebdt/CoCo/abertura/gerar_wobblemode.py'
parser = argparse.ArgumentParser(__doc__)
parser.add_argument("--output", type=Path, default=SOURCE.parent)
OUT = parser.parse_args().output.resolve()
OUT.mkdir(parents=True, exist_ok=True)
RECORDS = [2, 4, 7, 8, 10, 13, 14, 17, 20, 21, 24, 26, 30, 33, 35, 37]
sha = lambda data: hashlib.sha256(data).hexdigest()

spec = importlib.util.spec_from_file_location('wobblemode', CONVERTER)
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
font = w.FONT.read_bytes()
assert len(font) == 768
book = w.codebook(font)


def verify_preview(raw, preview):
    """Decode the font/SG bits independently of the encoder's codebook."""
    frame = np.frombuffer(raw, dtype=np.uint8).reshape(192, 32)
    padded = np.vstack((frame, np.full((1, 32), 0x80, dtype=np.uint8)))
    linear = w.srgb_to_linear(w.PALETTE)
    fields = np.empty((2, 192, 256, 3), dtype=np.float32)
    for field in range(2):
        for y in range(192):
            phase = y % 12
            for column in range(32):
                code = int(padded[y + field, column])
                if code & 0x80:
                    masks = (8, 4) if phase < 6 else (2, 1)
                    colors = [(code >> 4) & 7 if code & mask else w.BLACK for mask in masks]
                    pixels = [colors[0]] * 4 + [colors[1]] * 4
                else:
                    bits = font[(code & 63) * 12 + phase] ^ (255 if code & 64 else 0)
                    pixels = [w.BRIGHT_ORANGE if bits & (128 >> x) else w.DARK_ORANGE for x in range(8)]
                fields[field, y, column * 8:column * 8 + 8] = linear[pixels]
    expected = w.linear_to_srgb((fields[0] + fields[1]) * 0.5)
    assert np.array_equal(preview, expected)


sources = [SOURCE / f'scene_{i:02}.png' for i in range(1, 17)]
images = []
for source, record in zip(sources, RECORDS):
    started = time.monotonic()
    original = source.read_bytes()
    with Image.open(source) as im:
        size = list(im.size)
        reference = ImageOps.exif_transpose(im).convert('RGB').resize((256, 192), Image.Resampling.LANCZOS)
    frame = w.encode(np.asarray(reference), book)
    raw = frame.tobytes()
    assert len(raw) == 6144
    stem = f'SC{record:02}-WOBBLE'
    bin_name = stem + '.BIN'
    preview = w.preview(frame, book)
    verify_preview(raw, preview)
    binary = b'\x00\x18\x00\x0e\x00' + raw + b'\xff\x00\x00\x00\x00'
    (OUT / bin_name).write_bytes(binary)
    assert len(binary) == 6154 and (OUT / bin_name).read_bytes()[5:-5] == raw
    assert source.read_bytes() == original
    images.append(dict(source=source.name, source_size=size, source_sha256=sha(original), situation_record=record,
                       raw_bytes=len(raw), raw_sha256=sha(raw), decb=bin_name, decb_sha256=sha(binary)))
    print(f'{source.name} -> {bin_name}, BIN + preview verified ({time.monotonic()-started:.1f}s)', flush=True)

(OUT / 'manifest.json').write_text(json.dumps(dict(status='VERIFIED', count=len(images), mode='Wobblemode',
    width=256, height=192, stride=32, framebuffer_bytes=6144, originals_unchanged=True,
    framing='Full image resized with Lanczos; no crop', converter=str(CONVERTER), converter_sha256=sha(CONVERTER.read_bytes()),
    vdg_font_sha256=sha(font), preview='Linear-light average of two fields; not an emulator capture',
    verification='Independent alpha/SG glyph-bit decoder agrees with every preview pixel; BIN payload equals RAW',
    images=images), indent=2)+'\n')
