"""Convert the supplied Tiny Adventure PNGs with the existing EBDT encoder."""
import hashlib
import importlib.util
import json
from pathlib import Path
import time
import zipfile

import numpy as np
from PIL import Image, ImageDraw, ImageOps

SOURCE = Path(__file__).resolve().parent / 'originals'
CONVERTER = Path('/home/muriloq/ebdt/CoCo/abertura/gerar_wobblemode.py')
OUT = Path(__file__).resolve().parent
RECORDS = [2, 4, 7, 8, 10, 13, 14, 17, 20, 21, 24, 26, 30, 33, 35, 37]
sha = lambda data: hashlib.sha256(data).hexdigest()

spec = importlib.util.spec_from_file_location('wobblemode', CONVERTER)
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
font = w.FONT.read_bytes()
assert len(font) == 768
book = w.codebook(font)


def verify_preview(raw, png):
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
    with Image.open(png) as im:
        assert im.size == (256, 192)
        assert np.array_equal(np.asarray(im.convert('RGB')), expected)


sources = sorted(SOURCE.glob('*.png'))
assert len(sources) == len(RECORDS) == 16
images = []
previews = []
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
    raw_name, png_name, bin_name = stem + '.raw', stem + '.png', stem + '.BIN'
    (OUT / raw_name).write_bytes(raw)
    preview = Image.fromarray(w.preview(frame, book))
    preview.save(OUT / png_name)
    binary = b'\x00\x18\x00\x0e\x00' + raw + b'\xff\x00\x00\x00\x00'
    (OUT / bin_name).write_bytes(binary)
    assert len(binary) == 6154 and (OUT / bin_name).read_bytes()[5:-5] == raw
    verify_preview((OUT / raw_name).read_bytes(), OUT / png_name)
    assert source.read_bytes() == original
    previews.append(preview)
    images.append(dict(source=source.name, source_size=size, source_sha256=sha(original), situation_record=record,
                       raw=raw_name, raw_bytes=len(raw), raw_sha256=sha(raw), preview=png_name,
                       preview_sha256=sha((OUT / png_name).read_bytes()), decb=bin_name, decb_sha256=sha(binary)))
    print(f'{source.name} -> {bin_name}, raw + preview verified ({time.monotonic()-started:.1f}s)', flush=True)

sheet = Image.new('RGB', (4*272, 4*220), '#202020')
draw = ImageDraw.Draw(sheet)
for index, preview in enumerate(previews):
    x, y = (index % 4)*272+8, (index // 4)*220+8
    sheet.paste(preview, (x, y))
    draw.text((x, y+195), f'SC{RECORDS[index]:02}-WOBBLE', fill='white')
sheet.save(OUT / 'contact-sheet.png')
(OUT / 'manifest.json').write_text(json.dumps(dict(status='VERIFIED', count=len(images), mode='Wobblemode',
    width=256, height=192, stride=32, framebuffer_bytes=6144, originals_unchanged=True,
    framing='Full image resized with Lanczos; no crop', converter=str(CONVERTER), converter_sha256=sha(CONVERTER.read_bytes()),
    vdg_font_sha256=sha(font), preview='Linear-light average of two fields; not an emulator capture',
    verification='Independent alpha/SG glyph-bit decoder agrees with every preview pixel; BIN payload equals RAW',
    images=images), indent=2)+'\n')
(OUT / 'README.txt').write_text('''Wobblemode / Tiny Adventure

PT-BR
16 imagens completas, 256 x 192, sem recorte. Originais preservados.
SCnn-WOBBLE.raw: framebuffer de 6.144 bytes (192 linhas x 32 bytes).
SCnn-WOBBLE.BIN: o framebuffer com cabecalho DECB LOADM em $0E00.
SCnn corresponde ao numero da situacao usado pelos arquivos SG24.
SCnn-WOBBLE.png: previa da media de dois campos do Wobblemode.
contact-sheet.png: todas as 16 previas.
A previa nao simula cintilacao nem todos os efeitos de video composto.
Wobblemode exige rotina propria de exibicao; estes dados nao sao SG24 comum.
O viewer standalone usa os BINs e os carrega a partir de WOBBLE.DAT.
manifest.json registra origem, associacao, verificacao e hashes dos arquivos.

EN
16 complete images, resized to 256 x 192 without cropping. Originals unchanged.
SCnn-WOBBLE.raw: 6,144-byte framebuffer. SCnn-WOBBLE.BIN: DECB LOADM
wrapper loaded at $0E00. SCnn matches the existing SG24 situation number.
SCnn-WOBBLE.png: preview averaged from both Wobblemode fields.
PNG previews average both Wobblemode fields; they do not reproduce flicker or
all composite-video effects. A dedicated Wobblemode display driver is required.
The standalone viewer bundles the BIN payloads into WOBBLE.DAT.
''', encoding='utf-8')
archive = OUT / 'wobblemode-images.zip'
with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
    for path in sorted(OUT.iterdir()):
        if path.is_file() and path != archive:
            z.write(path, path.name)
print(archive, flush=True)
