"""Independent integer oracles for the committed runtime input vectors."""
import json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
class AtomicVectors(unittest.TestCase):
 def test_explicit_counter_and_cross_word_carry_vectors(self):
  cases=json.loads((ROOT/'tests/atomics.json').read_text())
  self.assertEqual(len(cases),8);self.assertEqual(len({c['id']for c in cases}),8)
  for case in cases:
   for vector in case['vectors']:
    a,b,c=vector['input'];expected=1
    if case['id']=='atomic_counter':
     high,low=divmod(((a<<16)|b)+c,65536)
     expected=(((high&65535)^((a+b)&65535))<<16)|low
    elif case['id']=='atomic_wide':
     carry,low=divmod(0xffff0000+a+b,2**32)
     high=0x12345678+carry
     expected=(high^low^c)&0xffffffff
    self.assertEqual(vector['expected'],expected,(case['id'],vector['input']))
