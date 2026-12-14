import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import os9


class ExecutionLimits(unittest.TestCase):
    def test_existing_defaults(self):
        self.assertEqual(os9.execution_limits('nitros9-l2', {}),
                         dict(simulated_seconds=240, wall_seconds=60))
        self.assertEqual(os9.execution_limits('nitros9-l1', {}),
                         dict(simulated_seconds=120, wall_seconds=30))

    def test_heavy_case_only_changes_simulated_time(self):
        for profile, watchdog in [('nitros9-l2', 60), ('nitros9-l1', 30)]:
            self.assertEqual(os9.execution_limits(profile, {'simulated_seconds': 1200}),
                             dict(simulated_seconds=1200, wall_seconds=watchdog))

    def test_invalid_limits(self):
        for value in [0, -1, True, False, '1200', 1.5, float('inf'), None]:
            with self.subTest(value=value), self.assertRaises(os9.RunnerError):
                os9.execution_limits('nitros9-l2', {'simulated_seconds': value})

    def test_parser_vectors_keep_the_explicit_ieee_oracle(self):
        root = Path(__file__).resolve().parents[2]
        cases = json.loads((root / 'tests/std/os9.json').read_text())
        overrides = {case['id']: vector['simulated_seconds']
                     for case in cases for vector in case['vectors']
                     if 'simulated_seconds' in vector}
        self.assertEqual(overrides, {'float_parse_boundaries64': 1200, 'os9_dirs': 600, 'os9_file_ops': 600})
        case = next(c for c in cases if c['id'] == 'float_parse_boundaries64')
        self.assertEqual(case['vectors'][0]['target_output_contains'],
                         ['PASS:float_parse_boundaries64'])

    def test_executor_uses_each_vector_budget_and_retains_watchdog(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ['boot.dsk', 'utility', 'xroar', 'coco3.rom', 'disk11.rom',
                         'test.os9', 'runner.os9', 'finish.os9']:
                (root / name).write_bytes(b'fixture')
            profile = dict(machine='coco3', ram_kib=512, boot='boot.dsk',
                           completion='native', startup='startup')
            emulator_calls = []

            def run(argv, **kwargs):
                if argv[0] == str(root / 'xroar'):
                    emulator_calls.append((argv, kwargs['timeout']))
                    raise subprocess.TimeoutExpired(argv, kwargs['timeout'])
                return SimpleNamespace(returncode=0, stdout=b'', stderr=b'')

            env = dict(XROAR=str(root / 'xroar'), OS9_TOOL=str(root / 'utility'),
                       COCO_ROMS=str(root), COCO3_ROM=str(root / 'coco3.rom'))
            with patch.object(os9, 'ROOT', root), \
                 patch.dict(os9.PROFILES, {'fixture': profile}), \
                 patch.dict(os.environ, env), patch.object(os9.subprocess, 'run', run):
                results = os9.execute_os9(root, [dict(input=[], expected=0),
                                                dict(input=[], expected=0, simulated_seconds=1200)],
                                          profile='fixture')
            self.assertEqual([int(argv[argv.index('-timeout') + 1])
                              for argv, _ in emulator_calls], [240, 1200])
            self.assertEqual([watchdog for _, watchdog in emulator_calls], [60, 60])
            self.assertEqual([r['simulated_seconds'] for r in results], [240, 1200])
            self.assertTrue(all(r['status'] == 'TIMEOUT' and not r['verified'] for r in results))
            runtime = json.loads((root / 'os9-runtime.json').read_text())
            self.assertEqual(runtime['vector_limits'],
                             [dict(simulated_seconds=240, wall_seconds=60),
                              dict(simulated_seconds=1200, wall_seconds=60)])
