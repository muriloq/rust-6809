import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from profile_std_memory import unpack,DEFAULT_CASES,ROOT
from memory_profile import case_profile,resolve

class ResourcePackets(unittest.TestCase):
 def test_default_cases_exist_on_both_platforms(self):
  import json
  for name in ['cases','os9']:
   registered={s['id'] for s in json.loads((ROOT/'tests/std'/(name+'.json')).read_text())}
   self.assertTrue(set(DEFAULT_CASES)<=registered)
 def test_full_u16_big_endian_metrics(self):
  values=[512,16,32,257,1,512,0,480,65535,256]
  before,after=unpack(b''.join(v.to_bytes(2,'big') for v in values))
  self.assertEqual(before,dict(capacity=512,live=16,peak=32,allocations=257,failures=1))
  self.assertEqual(after,dict(capacity=512,live=0,peak=480,allocations=65535,failures=256))
 def test_rejects_truncated_and_trailing_data(self):
  for n in [0,1,18,19,21,22,40]:
   with self.assertRaises(RuntimeError):unpack(bytes(n))
 def test_platform_profile_override_is_selected_explicitly(self):
  spec={'memory_profile':'default','memory_profile_by_profile':{'nitros9-l1':'os9-l1-64k'}}
  self.assertEqual(case_profile(spec,'nitros9-l1'),'os9-l1-64k')
  self.assertEqual(case_profile(spec,'nitros9-l2'),'default')
  self.assertEqual(resolve(case_profile(spec,'nitros9-l1'),'os9')['supervisor_memory_request_bytes'],0)
