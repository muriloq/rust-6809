import ast,json,re,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from l1_std_cases import ROOT,KEYS,file_oracle,float_vectors,render_combo,specs
import rustc_std

class SmallL1Cases(unittest.TestCase):
 def test_known_carry_boundary_oracle(self):
  self.assertEqual(file_oracle(75).hex(),'1e2d728de9043f8543424140474645445b5a59585f5e5d5c53525150575655546b')
  self.assertTrue(all(len(file_oracle(k))==33 for k in KEYS))
 def test_generated_sources_and_manifest(self):
  for kind in ['btree','hash']:
   self.assertEqual((ROOT/f'tests/std/combo_{kind}_file_l1.rs').read_text(),render_combo(kind))
  self.assertEqual(json.loads((ROOT/'tests/std/os9_l1.json').read_text()),specs())
 def test_all_float_expectations_and_special_inputs_preserved(self):
  full=(ROOT/'tests/std/float_parse_boundaries64.rs').read_text();small=(ROOT/'tests/std/float_parse64_l1.rs').read_text()
  self.assertEqual(len(float_vectors(small)),21);self.assertEqual(float_vectors(full),float_vectors(small))
  inputs=lambda s:[ast.literal_eval(v) for v in re.findall(r'for s in (\[[^\]]*\])',s)]
  self.assertEqual(inputs(full),inputs(small));self.assertEqual(sum(map(len,inputs(small))),15)

class OS9Budgets(unittest.TestCase):
 def run_driver(self,extra):
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp);(out/'build.json').write_text('{"platform":"os9"}');(out/'sysroot').mkdir()
   args=['rustc_std.py',str(out/'case.rs'),'--output',str(out/'program'),'--sysroot',str(out/'sysroot'),*extra]
   with patch.object(sys,'argv',args),patch('rustc_std.compile_os9') as compile:
    rustc_std.main();return compile.call_args.args[0]
 def test_default_abi_and_memory_policy_stay_unchanged(self):
  a=self.run_driver([]);self.assertEqual((a.os9_stack_bytes,a.os9_memory_request_bytes,a.freestanding),(6144,8192,False))
 def test_explicit_small_profile_and_core_adapter(self):
  a=self.run_driver(['--os9-stack-bytes','3072','--os9-memory-request-bytes','0','--freestanding'])
  self.assertEqual((a.os9_stack_bytes,a.os9_memory_request_bytes,a.freestanding),(3072,0,True))
 def test_invalid_memory_budgets_are_rejected(self):
  for args in [['--os9-stack-bytes','2559'],['--os9-stack-bytes','0'],['--os9-memory-request-bytes','-256'],['--os9-memory-request-bytes','65536']]:
   with self.assertRaises(SystemExit),patch('sys.stderr'):self.run_driver(args)

class L1StressOracles(unittest.TestCase):
 def test_stream_byte_boundaries(self):
  spec=next(s for s in specs() if s['id']=='stream_collections_l1_k75')
  data=bytes.fromhex(spec['vectors'][0]['expected_files']['STREAM.BIN'])
  self.assertEqual(len(data),257)
  self.assertEqual([data[i] for i in [0,127,128,255,256]],[75,186,203,58,74])
 def test_stable_record_order_keeps_duplicate_payloads(self):
  v=next(s for s in specs() if s['id']=='record_sort_l1_duplicates')['vectors'][0]
  self.assertEqual(v['expected_files']['SORTED.BIN'],'00000000ff0001feff03ffff03010003ff7f800001ff0080')
 def test_stream_and_record_budgets_remain_bounded(self):
  for s in specs():
   self.assertEqual(s['memory_profile'],'os9-l1-64k')
   self.assertEqual(s['os9_memory_request_bytes'],0)
   self.assertEqual(s['os9_stack_bytes'],3072 if s.get('freestanding') else 2560 if s['id']=='float_parse64_std_l1' else 1536)
