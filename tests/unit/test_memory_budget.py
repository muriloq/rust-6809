import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from memory_profile import resolve,footprint
class MemoryBudget(unittest.TestCase):
 def test_profile_defaults_and_override(self):
  p=resolve('os9-l1-64k','os9');self.assertEqual((p['stack_bytes'],p['memory_request_bytes'],p['footprint_limit_bytes']),(3072,0,32768))
  self.assertEqual(resolve('os9-l1-64k','os9',2560)['stack_bytes'],2560)
  self.assertEqual(resolve(None,'os9')['memory_request_bytes'],8192)
  self.assertEqual(p['supervisor_memory_request_bytes'],0)
  self.assertEqual(resolve(None,'os9')['supervisor_memory_request_bytes'],4096)
 def test_platform_and_typo(self):
  for name,platform in [('os9-l1-64k','decb'),('typo','os9')]:
   with self.assertRaises(ValueError):resolve(name,platform)
 def module(self,size,data):
  b=bytearray(size);b[:2]=b'\x87\xcd';b[2:4]=size.to_bytes(2,'big');b[11:13]=data.to_bytes(2,'big');return b
 def test_page_rounding_and_exact_budget(self):
  b=self.module(257,257);self.assertEqual(footprint(b,1024)['footprint_bytes'],1024)
  with self.assertRaisesRegex(ValueError,'page-rounded 1024 > 1023'):footprint(b,1023)
 def test_bad_header_and_length(self):
  for b in [b'',bytes(30),self.module(20,10)+b'x']:
   with self.assertRaises(ValueError):footprint(b)
