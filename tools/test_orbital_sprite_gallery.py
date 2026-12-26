#!/usr/bin/env python3
"""Validate packed-byte rendering, embedded animations and offline browser layout."""
import base64
from html.parser import HTMLParser
from io import BytesIO
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageSequence
from build_orbital_sprite_gallery import MODES, decode, generate, sg_pair
from pack_orbital_art import frames, pack


class Images(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.images = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag == 'img':
            self.images.append(dict(attrs))


class GalleryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = TemporaryDirectory()
        cls.gallery = Path(cls.folder.name) / 'index.html'
        generate(cls.gallery)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_pmode_only_gallery(self):
        path = Path(self.folder.name) / 'pmodes.html'
        generate(path, ('pmode3', 'pmode4'))
        html = path.read_text()
        images = Images(html).images
        self.assertEqual(sum(i['class'] == 'frame' for i in images), 58)
        self.assertEqual(sum(i['class'] == 'animation' for i in images), 16)
        self.assertNotIn('SG24', html)
        self.assertIn('58 quadros estáticos · 16 GIFs', html)

    def test_alternate_pmode3_gallery(self):
        path = Path(self.folder.name) / 'alternate.html'
        generate(path, ('pmode3',), alternate_palette=True)
        html = path.read_text()
        self.assertIn('29 quadros estáticos · 8 GIFs', html)
        self.assertIn('PMODE 3 (CSS=1)', html)
        self.assertIn('pmode3-alternate-sprites.json', html)
        first = Images(html).images[1]
        actual = Image.open(BytesIO(base64.b64decode(first['src'].split(',')[1])))
        expected = decode(pack('pmode3', alternate_palette=True)[:64], 16, 'pmode3',
                          alternate_palette=True)
        self.assertEqual(actual.tobytes(), expected.tobytes())

    def test_pmode4_square_frames_and_pair_color(self):
        # Each packed pair selects one square color cell in the gallery.
        image = decode(bytes([0x1b]) * 64, 16, 'pmode4')
        self.assertEqual(image.size, (16, 16))
        self.assertEqual([image.getpixel((x, 0)) for x in range(4)],
                         [(0, 0, 0), (255, 128, 0), (0, 0, 255), (255, 255, 255)])
        self.assertEqual(decode(bytes(256), 32, 'pmode4').size, (32, 32))

    def test_sg24_x4_repeats_original_rows(self):
        for size in (16, 32):
            data = bytes(0x80 | (i % 128) for i in range(size * size // 2))
            original = decode(data, size, 'sg24-orig')
            square = decode(data, size, 'sg24-x4')
            self.assertEqual(square.size, (size * 4, size * 4))
            for y in range(size * 4):
                self.assertEqual(square.crop((0, y, size * 4, y + 1)).tobytes(),
                                 original.crop((0, y // 4, size * 4, y // 4 + 1)).tobytes())

    def test_sg24_masks(self):
        for bits, expected in [(0, (False, False)), (10, (True, False)),
                               (5, (False, True)), (15, (True, True))]:
            self.assertEqual(tuple(c != '#000000' for c in sg_pair(0xb0 | bits)), expected)
        self.assertEqual(sg_pair(0xba), ('#ff0000', '#000000'))

    def test_embedded_frames_and_gifs(self):
        html = self.gallery.read_text()
        images = Images(html).images
        self.assertEqual(sum(i['class'] == 'frame' for i in images), 116)
        self.assertEqual(sum(i['class'] == 'animation' for i in images), 32)
        for mode in MODES:
            packed = pack(mode)
            self.assertEqual(len(packed), 4864 if mode.startswith('sg24') else 2432)
            offset = 0
            for actor, pose, size in frames():
                length = size * size // (2 if mode.startswith('sg24') else 4)
                expected = decode(packed[offset:offset+length], size, mode)
                name = actor.split('/')[-1].title()
                item = next(i for i in images if i['alt'] == f'{name}, quadro {pose}, {mode}')
                actual = Image.open(BytesIO(base64.b64decode(item['src'].split(',')[1])))
                self.assertEqual(actual.size, expected.size)
                self.assertEqual(actual.tobytes(), expected.tobytes())
                offset += length
            self.assertEqual(offset, len(packed))
        for item in images:
            if item['class'] != 'animation':
                continue
            name, label = item['alt'].split(', animação em ')
            mode = {'PMODE 4': 'pmode4', 'PMODE 3': 'pmode3', 'SG24 original': 'sg24-orig', 'SG24 ×4': 'sg24-x4'}[label]
            poses = [1, 2, 3, 2] if name == 'Dragon' else [1, 2] if name == 'Defender' else [1, 2, 3, 4]
            gif = Image.open(BytesIO(base64.b64decode(item['src'].split(',')[1])))
            self.assertEqual(gif.n_frames, len(poses))
            self.assertEqual(gif.info['loop'], 0)
            for frame, pose in zip(ImageSequence.Iterator(gif), poses):
                self.assertEqual(frame.info['duration'], 160)
                still = next(i for i in images if i['alt'] == f'{name}, quadro {pose}, {mode}')
                expected = Image.open(BytesIO(base64.b64decode(still['src'].split(',')[1])))
                self.assertEqual(frame.convert('RGB').tobytes(), expected.tobytes())


if __name__ == '__main__':
    unittest.main()
