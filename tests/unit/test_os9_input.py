import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from coco import RunnerError
import os9_input
from test_std_os9 import host_stdin

class KeyboardProtocol(unittest.TestCase):
    vector = {'keyboard_protocol': {'version': 1, 'keys': [65, 90, 48]}}

    def test_binary_host_input_preserves_every_byte(self):
        data = bytes(range(256))
        self.assertEqual(host_stdin({'stdin_hex': data.hex(), 'binary_stdin': True}), data)
        self.assertEqual(host_stdin({'stdin_hex': '410d0a'}), b'A\n\n')
        with self.assertRaises(ValueError):host_stdin({'stdin_hex': '', 'binary_stdin': 'true'})

    def test_protocol_validation(self):
        self.assertEqual(os9_input.keys_for(self.vector), [65, 90, 48])
        self.assertEqual(os9_input.keys_for({'keyboard_protocol': {'version': 1, 'keys': [65, 13, 90]}}), [65, 13, 90])
        for protocol in [None, {}, {'version': True, 'keys': [65, 90, 48]},
                         {'version': 2, 'keys': [65, 90, 48]},
                         {'version': 1, 'keys': [65, True, 48]},
                         {'version': 1, 'keys': [65, 90]},
                         {'version': 1, 'keys': [65, 90, 0]}]:
            with self.subTest(protocol=protocol), self.assertRaises(RunnerError):
                os9_input.keys_for({'keyboard_protocol': protocol})

    def run_observer(self, phases, directory, legacy=False):
        class Remote:
            phase = 0
            def command(self, command):
                if command == 'c': self.phase = next(phases)
                return 'S05' if command == 'c' else 'OK'
            def registers(self): return {'a': self.phase, 'x': self.phase, 'pc': 0x1000}
        commands = []
        def monitor(remote, command):
            commands.append(command)
            if command == 'input version': return 'coco-input-v1'
            if command == 'input matrix': return 'ff fe ff ff ff ff ff ff'
            return ''
        path = Path(directory) / 'trace.json'
        with patch.object(os9_input, 'monitor', monitor):
            result = os9_input.observe(Remote(), self.vector, path, legacy_keyboard=legacy)
        return result, commands, json.loads(path.read_text())

    def test_complete_requires_every_ordered_transition(self):
        with tempfile.TemporaryDirectory() as directory:
            result, commands, trace = self.run_observer(iter(range(1, 8)), directory)
        self.assertTrue(result['keyboard_protocol_complete'])
        self.assertEqual([e['phase'] for e in result['external_keyboard_events']], list(range(1, 8)))
        self.assertEqual([c for c in commands if c.startswith('input key ')],
                         ['input key 65 1', 'input key 90 1', 'input key 48 1'])
        self.assertEqual(trace['state'], 'complete')
        self.assertEqual(commands.count('input reset'), 5)

    def test_early_guest_failure_is_not_full_protocol_coverage(self):
        with tempfile.TemporaryDirectory() as directory:
            result, commands, trace = self.run_observer(iter([1, 7]), directory)
        self.assertFalse(result['keyboard_protocol_complete'])
        self.assertEqual(trace['state'], 'early finish')
        self.assertEqual(commands[-1], 'input reset')

    def test_out_of_order_phase_is_runner_error(self):
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(RunnerError):
            self.run_observer(iter([2]), directory)

    def test_matching_output_alone_cannot_pass(self):
        for resources in [{}, {'keyboard_protocol_complete': False}]:
            with self.subTest(resources=resources), self.assertRaises(RunnerError):
                os9_input.require_completion({'status': 'PASS', 'resources': resources})
        os9_input.require_completion({'status': 'PASS', 'resources': {'keyboard_protocol_complete': True}})
        # Preserve a numerical guest failure rather than masking it with a
        # subsequent observer-completeness error.
        os9_input.require_completion({'status': 'WRONG_RESULT', 'actual': 0xbad70001})

    def test_legacy_shift_chord_preserves_logical_expected_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            result, commands, _ = self.run_observer(iter(range(1, 8)), directory, legacy=True)
        self.assertEqual(result['keys'], [65, 90, 48])
        self.assertEqual([c for c in commands if c.startswith('input key ')],
                         ['input key 97 1', 'input key 122 1', 'input key 48 1'])
