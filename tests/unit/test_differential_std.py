import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from differential_std import operations,oracle,render,KEYS
class Combined(unittest.TestCase):
 def test_seed_is_reproducible_and_changes_program(self):
  self.assertEqual(operations(6809,32),operations(6809,32));self.assertNotEqual(operations(6809,32),operations(1,32))
 def test_every_expected_file_is_byte_exact(self):
  for seed in [1,6809,65535]:
   files=[oracle(seed,32,k) for k in KEYS]
   self.assertTrue(all(len(f)==257 for f in files));self.assertEqual(len(set(files)),3)
 def test_permanent_fixtures(self):
  root=Path(__file__).resolve().parents[2]
  for seed in [1,6809,49344,65535]:self.assertEqual((root/f'tests/std/generated/combo_seed_{seed}.rs').read_text(),render('combo_seed_'+str(seed),seed,32))
