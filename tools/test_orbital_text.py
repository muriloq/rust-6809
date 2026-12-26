#!/usr/bin/env python3
"""Compare native string rendering with the previous build's actual font data."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random

from bench_measure import delta_cycles, ticks
from benchmark_orbital_blitters import calibrate
from coco import CoCo
from ebdt_disk import read_files
from orbital_artifact import disk_path
from smoke import symbols
from std_disk_gate import prepare, release
from test_orbital_patrol import Session, game_start

ROOT = Path(__file__).resolve().parents[1]


def reference_font(build):
    lines = (build / 'game/program.map').read_text().splitlines()
    binary = (build / 'game/test.bin').read_bytes()
    start = int.from_bytes(binary[3:5], 'big')
    def symbol(name):
        matches = [line.split() for line in lines if line.rstrip().endswith(name) and '/' not in line]
        assert len(matches) == 1, name
        address, size = int(matches[0][0],16), int(matches[0][2],16)
        return binary[5 + address - start:5 + address - start + size]
    legacy = any(line.rstrip().endswith('coco_orbital_patrol::lettering::standard::TABLE') for line in lines)
    manifest = json.loads((build/'manifest.json').read_text())
    font_address = manifest.get('font_address')
    if font_address:
        resource = read_files(disk_path(build).read_bytes())['SHIP.BIN']['data']
        origin = int.from_bytes(resource[3:5], 'big')
        lookup = bytearray(128)
        chars = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz .+/_->!:,"
        chars = chars[:manifest.get('font_glyph_count', 70)]
        font_stride = manifest.get('font_stride', 14)
        offset = 5 + font_address - origin
        native = resource[offset:offset + font_stride * len(chars)]
        for slot, char in enumerate(chars):
            lookup[char] = slot
        raw = native + lookup
        stride = 14
        if font_stride == 7:
            data = bytearray()
            for i, row in enumerate(native):
                mask = sum(3 << (14-2*x) for x in range(5) if row & (0x80 >> x))
                data.extend((mask | (row & 7 if i % 7 == 0 else 0)).to_bytes(2, 'big'))
        else:
            data = native
    elif legacy:
        raw = symbol('coco_orbital_patrol::lettering::standard::TABLE')
        data, lookup = raw[:-128], raw[-128:]
        stride = 15
    else:
        data, lookup = symbol('orbital_glyphs'), symbol('orbital_lookup')
        stride = len(data) // (max(lookup) + 1)
        raw = data + lookup
    assert stride in (14,15) and len(lookup) == 128 and len(data) % stride == 0
    glyphs = []
    for i in range(0,len(data),stride):
        width = data[i+14] if legacy else data[i] if stride == 15 else data[i+1] & 7
        at = i if legacy or stride == 14 else i+1
        rows = [int.from_bytes(data[j:j+2],'big') & 0xffc0 for j in range(at,at+14,2)]
        glyphs.append((width,rows))
    assert glyphs[0][0] == 5
    return glyphs, lookup, raw


def expected_page(text, x, ink, background, glyphs, lookup, replace_ink=False):
    if x is None:
        width = max(0, sum(4 if glyphs[lookup[ch & 127]][0] == 0
                           else glyphs[lookup[ch & 127]][0] + 1 for ch in text) - 1)
        x = max(0, 128 - width) // 2
    page = bytearray([background] * 256)
    for ch in text:
        width, rows = glyphs[lookup[ch & 127]]
        if width == 0:
            x += 4
            continue
        if x + width > 128:
            break
        for row, word in enumerate(rows):
            mask = word >> (2 * (x & 3))
            word = mask & (ink * 0x5555)
            if replace_ink:
                page[row * 32 + x // 4] &= 255 ^ (mask >> 8)
                page[row * 32 + x // 4 + 1] &= 255 ^ (mask & 255)
            page[row * 32 + x // 4] |= word >> 8
            if word & 255:
                page[row * 32 + x // 4 + 1] |= word & 255
        x += width + 1
    return page


def vectors():
    for ch in range(256):
        for x in (0, 1, 2, 3, None):
            for ink in range(4):
                yield bytes([ch]), x, ink, (0, 0xa5, 255)[(ch + ink) % 3]
    for text in (b'', b' ', b'   ', b'Score 999999', b'Press Space to Begin',
                 b'AbCd ef-+/_>', b'0123456789' * 6, bytes(range(32, 128))):
        for x in (None, 0, 1, 2, 3, 25, 80, 120, 123, 124, 125, 126, 127, 128, 255):
            for ink in range(4):
                yield text, x, ink, 0xa5
    rng = random.Random(6809)
    for _ in range(256):
        yield bytes(rng.randrange(256) for _ in range(rng.randrange(64))), rng.choice([None, *range(132)]), rng.randrange(4), rng.choice((0, 0xa5, 255))


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--reference', type=Path, required=True)
    p.add_argument('--build', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    glyphs, lookup, old_font = reference_font(args.reference)
    manifest = json.loads((args.build/'manifest.json').read_text())
    font_address = manifest.get('font_address')
    replace_ink = manifest.get('pmode3_blue_background') or manifest.get('pmode3_alternate_palette')
    scratch_base = 0x4800 if font_address else 0x4400
    labels = symbols(args.build / 'game/program.map')
    disk = args.output / 'text.dsk'
    disk.write_bytes(prepare(disk_path(args.build).read_bytes()))
    os.environ['XROAR'] = str(ROOT / '.tools/xroar-input/bin/xroar')
    samples = []
    with CoCo(disk, args.output / 'xroar.log', pseudo_regs=True) as machine:
        r = machine.remote
        r.sock.settimeout(60)
        release(r)
        game_start(r, labels)
        Session(r, labels, 16).presented()
        calibrate(r)
        saved = r.registers()
        scratch, destination = r.read(scratch_base, 256), r.read(0x0df0, 272)
        try:
            # Verify the table migration separately from the pixel oracle.
            actual_glyphs, actual_lookup, actual_raw = reference_font(args.build)
            assert all(glyphs[lookup[ch]] == actual_glyphs[actual_lookup[ch]]
                       for ch in range(128) if lookup[ch] or not actual_lookup[ch])
            if font_address:
                assert r.read(font_address, len(actual_raw)-128) == actual_raw[:-128]
            else:
                assert r.read(labels['orbital_glyphs'],len(actual_raw)-128) + r.read(labels['orbital_lookup'],128) == actual_raw
            for i, (text, x, ink, background) in enumerate(vectors()):
                assert len(text) <= 96
                packet = (b'\x0e\0' + (scratch_base+16).to_bytes(2, 'big')
                          + len(text).to_bytes(2, 'big') + (65535 if x is None else x).to_bytes(2, 'big')
                          + bytes([ink * 0x55]))
                expected = expected_page(text, x, ink, background, actual_glyphs, actual_lookup, replace_ink)
                r.write(scratch_base, packet)
                if text:
                    r.write(scratch_base+0x10, text)
                r.write(scratch_base+0xb0, bytes([0xcc] * 48))
                r.write(scratch_base+0xde, saved['pc'].to_bytes(2, 'big'))
                r.write(0x0df0, bytes([0x5a] * 16) + bytes([background] * 256))
                for reg, value in [('s', scratch_base+0xde), ('x', scratch_base), ('y', 0x1234),
                                   ('u', 0xabcd), ('pc', labels['orbital_text'])]:
                    r.set_register(reg, value)
                start = ticks(r)
                r.until(saved['pc'])
                cycles = delta_cycles(start, ticks(r))
                assert r.read(0x0df0, 272) == bytes([0x5a] * 16) + expected, (i, text, x, ink, background)
                actual = r.read(scratch_base, 9)
                assert actual[:4] == packet[:4] and actual[8] == packet[8]
                if text:
                    assert r.read(scratch_base+0x10, len(text)) == text
                after = r.registers()
                assert (after['x'], after['y'], after['u'], after['s'], after['dp']) == (scratch_base, 0x1234, 0xabcd, scratch_base+0xe0, saved['dp'])
                assert after['cc'] & 0x50 == saved['cc'] & 0x50
                keep = (25 if replace_ink else 26) - (16 if manifest.get('font_stride') == 7 else 0)
                assert r.read(scratch_base+0xb0, keep) == bytes([0xcc] * keep), 'native text stack exceeded its budget'
                samples.append(dict(case=i, length=len(text), centered=x is None, cycles=cycles))
                if (i + 1) % 1024 == 0:
                    print(i + 1, 'text cases PASS', flush=True)
        finally:
            r.write(scratch_base, scratch)
            r.write(0x0df0, destination)
            for name in ('cc', 'a', 'b', 'dp', 'x', 'y', 'u', 's', 'pc'):
                r.set_register(name, saved[name])
    report = dict(status='PASS', cases=len(samples), reference_font_sha256=hashlib.sha256(old_font).hexdigest(),
                  coverage='all 256 input bytes; four inks; all alignments; centering, blanks, empty and long strings, fallback, clipping and random strings; pixel/gap guards, table migration, X/Y/U/S/DP and interrupt masks',
                  native_stack_bound_including_return=(23 if replace_ink else 22) + (16 if manifest.get('font_stride') == 7 else 0), samples=samples)
    (args.output / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
    print('PASS', len(samples), 'text cases', flush=True)


if __name__ == '__main__':
    main()
