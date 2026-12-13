"""The flat Z80 runner must reject corrupt or ambiguous linked images."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from benchmark_z80 import ihex

def record(address,kind,payload=b''):
 raw=bytes([len(payload)])+address.to_bytes(2,'big')+bytes([kind])+payload
 return ':'+(raw+bytes([-sum(raw)&255])).hex()

class ImageTests(unittest.TestCase):
 def test_addresses_and_bytes(self):
  memory,loaded=ihex(record(0x1000,0,b'\x00\xc9')+'\n'+record(0,1))
  self.assertEqual(memory[0x1000:0x1002],b'\x00\xc9');self.assertEqual(loaded,{0x1000,0x1001})
 def test_checksum(self):
  with self.assertRaises(ValueError):ihex(':0210000000c900\n'+record(0,1))
 def test_overlap(self):
  with self.assertRaises(ValueError):ihex(record(0x1000,0,b'a')+'\n'+record(0x1000,0,b'b')+'\n'+record(0,1))
 def test_eof_required(self):
  with self.assertRaises(ValueError):ihex(record(0x1000,0,b'a'))
 def test_record_after_eof(self):
  with self.assertRaises(ValueError):ihex(record(0,1)+'\n'+record(0x1000,0,b'a'))
