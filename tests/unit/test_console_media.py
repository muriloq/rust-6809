"""Bounds and preservation checks for opt-in private console boot media."""
import sys
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from console_media import modules,replace_modules
from build_console_driver import patched_source


def module(name,payload=b'body'):
    raw=bytearray(b'\x87\xcd\0\0\0\x09\xc1\x80\0')
    encoded=bytearray(name.encode('ascii'));encoded[-1]|=128
    raw.extend(encoded+payload+b'crc');raw[2:4]=len(raw).to_bytes(2,'big')
    return bytes(raw)


class ConsoleMedia(unittest.TestCase):
    def test_replace_preserves_unrelated_modules_byte_for_byte(self):
        a=module('Kernel');b=module('CoVDG');c=module('Init');new=module('CoVDG',b'longer driver')
        replaced=replace_modules(a+b+c,{'covdg':new})
        self.assertEqual(replaced,a+new+c)
        self.assertEqual([n for n,_ in modules(replaced)],['Kernel','CoVDG','Init'])
    def test_append_descriptor_without_replacing_driver(self):
        original=module('CoVDG');v1=module('V1')
        self.assertEqual(replace_modules(original,{'v1':v1}),original+v1)
    def test_truncated_and_unterminated_modules_are_rejected(self):
        raw=module('Driver')
        for broken in [raw[:-1],b'garbage'+raw,raw+b'garbage',raw[:4]+b'\xff\xff'+raw[6:]]:
            with self.assertRaises(ValueError):modules(broken)
        broken=bytearray(raw);broken[9:-3]=bytes(x&127 for x in broken[9:-3])
        with self.assertRaises(ValueError):modules(broken)
    def test_wrong_replacement_is_rejected(self):
        with self.assertRaises(ValueError):replace_modules(module('CoVDG'),{'CoVDG':module('Other')})
        with self.assertRaises(ValueError):replace_modules(module('CoVDG'),{'CoVDG':module('CoVDG')+module('Extra')})
    def test_upstream_drift_fails_before_patching(self):
        for source in ['no matching source','SetStat             comb\nSetStat             comb']:
            with self.assertRaises(ValueError):patched_source(source,'extension')
