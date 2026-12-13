import random
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools'))
from float_parse_oracle import bits


class ExactDecimalOracle(unittest.TestCase):
    def test_literal_boundaries_and_even_ties(self):
        for text, width, expected in [
            ('-0',64,0x8000000000000000), ('0.1',64,0x3fb999999999999a),
            ('4.9406564584124654e-324',64,1), ('2.4703282292062327e-324',64,0),
            ('2.4703282292062328e-324',64,1), ('2.2250738585072014e-308',64,0x0010000000000000),
            ('1.7976931348623157e308',64,0x7fefffffffffffff),
            ('1.7976931348623159e308',64,0x7ff0000000000000),
            ('9007199254740993',64,0x4340000000000000), ('9007199254740995',64,0x4340000000000002),
            ('16777217',32,0x4b800000), ('16777219',32,0x4b800002),
            ('1.401298464324817e-45',32,1), ('7.006492321624085e-46',32,0),
            ('7.006492321624086e-46',32,1), ('3.4028236e38',32,0x7f800000),
        ]:
            self.assertEqual(bits(text,width),expected,(text,width))
    def test_binary32_avoids_double_rounding(self):
        # Slightly above an f32 midpoint but below binary64's resolution there.
        text='1.0000000596046447753906250000000000000000000000000000000000000001'
        self.assertEqual(bits(text,32),0x3f800001)
        self.assertEqual(struct.unpack('>I',struct.pack('>f',float(text)))[0],0x3f800000)
    def test_seeded_binary64_agrees_with_host_parser(self):
        rng=random.Random(6809)
        for _ in range(500):
            text=('-' if rng.getrandbits(1) else '')+str(rng.getrandbits(100))+'e'+str(rng.randrange(-350,320))
            self.assertEqual(bits(text,64),struct.unpack('>Q',struct.pack('>d',float(text)))[0],text)
    def test_invalid_ascii_grammar(self):
        for text in ['', '.', '1e', ' 1', '1 ', '1_0', '+-1', 'NaN', '١']:
            with self.assertRaises(ValueError):bits(text,64)
