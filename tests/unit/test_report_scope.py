"""Auditing an explicit subset must never make an incomplete matrix pass."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]


class AuditScope(unittest.TestCase):
    def audit(self, directory, *flags):
        output = directory / 'audit.json'
        run = subprocess.run([sys.executable, str(ROOT / 'tools/report_results.py'),
                              '--results-dir', str(directory), '--output', str(output), *flags],
                             cwd=ROOT, capture_output=True, text=True)
        self.assertNotEqual(run.returncode, 0)
        report = json.loads(output.read_text())
        self.assertEqual(report['status'], 'INCOMPLETE_OR_FAILED')
        return report

    def test_default_still_requires_all_available_targets(self):
        with tempfile.TemporaryDirectory() as directory:
            report = self.audit(Path(directory))
        profiles = json.loads((ROOT / 'tests/os9_profiles.json').read_text())
        expected = {'decb', 'rom', *(p['result_id'] for p in profiles.values() if p['available'])}
        self.assertEqual(set(report['failures']), {name + ': missing summary' for name in expected})

    def test_rom_scope_keeps_normal_and_panic_cases(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory);(folder / 'rom-summary.json').write_text('[]')
            report = self.audit(folder, '--target', 'rom')
        self.assertEqual(report['suite'], 'all')
        normal = json.loads((ROOT / 'tests/cases.json').read_text())[0]['id']
        panic = json.loads((ROOT / 'tests/panic.json').read_text())[0]['id']
        self.assertIn(repr(normal), report['failures'][0])
        self.assertIn(repr(panic), report['failures'][0])

    def test_extra_panic_replay_has_its_own_explicit_matrix(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory);(folder / 'rom-panic-summary.json').write_text('[]')
            report = self.audit(folder, '--target', 'rom', '--suite', 'panic')
        self.assertEqual(report['suite'], 'panic')
        normal = json.loads((ROOT / 'tests/cases.json').read_text())[0]['id']
        panic = json.loads((ROOT / 'tests/panic.json').read_text())[0]['id']
        self.assertNotIn(repr(normal), report['failures'][0])
        self.assertIn(repr(panic), report['failures'][0])
