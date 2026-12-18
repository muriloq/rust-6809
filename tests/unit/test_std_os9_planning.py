"""Keep level-specific exclusions out of compilation and execution."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools'))
from test_std_os9 import plan_cases


class LevelPlanningTests(unittest.TestCase):
    def test_unrestricted_cases_keep_both_levels(self):
        jobs, skipped = plan_cases([dict(id='ordinary')], ['0','2'], ['nitros9-l1','nitros9-l2'])
        self.assertEqual(len(jobs), 4)
        self.assertEqual(skipped, [])

    def test_exclusion_preserves_other_cases_and_opts(self):
        specs = [dict(id='large',os9_levels=[2]), dict(id='small')]
        jobs, skipped = plan_cases(specs, ['0','2'], ['nitros9-l1','nitros9-l2'])
        self.assertEqual(len(jobs), 6)
        self.assertEqual({(r['id'],r['opt'],r['profile']) for r in skipped},
                         {('large',o,'nitros9-l1') for o in ['0','2']})
        self.assertTrue(all(r['status']=='SKIPPED' for r in skipped))

    def test_invalid_level_metadata_is_rejected(self):
        for levels in [[], '2', [True], [0], [2,2], [2,'1'], [{}]]:
            with self.subTest(levels=levels), self.assertRaises(ValueError):
                plan_cases([dict(id='invalid',os9_levels=levels)], ['2'], ['nitros9-l1'])

    def test_all_three_families_are_excluded_on_level_one(self):
        for manifest,count in [('tests/basic09_small.json',3),('tests/basic09_individual.json',21)]:
            specs = json.loads((ROOT/manifest).read_text())
            jobs, skipped = plan_cases(specs, ['0','2'], ['nitros9-l1'])
            self.assertEqual(jobs, [])
            self.assertEqual(len(skipped), count*2)
            jobs, skipped = plan_cases(specs, ['0','2'], ['nitros9-l2','tandy-l2'])
            self.assertEqual(len(jobs), count*4)
            self.assertEqual(skipped, [])

    def test_all_excluded_cli_does_not_build_or_run_controls(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)/'results'
            result = subprocess.run([sys.executable,str(ROOT/'tools/test_std_os9.py'),
                '--manifest',str(ROOT/'tests/basic09_individual.json'),'--profile','nitros9-l1',
                '--sysroot',str(Path(directory)/'missing-sysroot'),'--output',str(out)],
                text=True,capture_output=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            summary = json.loads((out/'summary.json').read_text())
            self.assertEqual(summary['status'],'SKIPPED')
            self.assertEqual(len(summary['skipped']),42)
            self.assertEqual(summary['results'],[])
            self.assertEqual(summary['negative_controls'],[])
            self.assertFalse((out/'sysroot').exists())


if __name__ == '__main__':
    unittest.main()
