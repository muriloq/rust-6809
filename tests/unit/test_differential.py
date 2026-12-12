import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from differential import evaluate, generate, reduce_steps, render, discrepancies


class DifferentialTests(unittest.TestCase):
    def test_seed_reproduces_structured_program(self):
        self.assertEqual(generate(0x6809), generate(0x6809))
        self.assertNotEqual(generate(0x6809), generate(0x680a))
        for step in generate(0xffffffff)['steps']:
            self.assertIn(step['op'], range(6))
            self.assertIn(step['k'], range(1, 16))
            self.assertIn(step['imm'], range(65536))
        self.assertIn('for round in 0..(c & 7)', render(generate(1)))

    def test_oracle_known_join_and_wrapping_results(self):
        program = dict(seed=1, steps=[dict(op=0, imm=1, k=1), dict(op=5, imm=0, k=1)])
        self.assertEqual(evaluate(program, 0, 1, 1), 0x00010002)
        # Wrapping 65535 + 1 + 1 becomes 1, followed by a swap.
        self.assertEqual(evaluate(program, 65535, 1, 1), 0x5554fffe)

    def test_reducer_preserves_interesting_operation_and_budget(self):
        program = generate(1)
        interesting = lambda candidate, _: any(s['op'] == 3 for s in candidate['steps'])
        reduced, attempts = reduce_steps(program, interesting, budget=24)
        self.assertEqual([s['op'] for s in reduced['steps']], [3])
        self.assertLessEqual(attempts, 24)
        self.assertEqual(len(program['steps']), 12)
        self.assertEqual(reduce_steps(program, interesting, budget=0)[0], program)

    def test_non_value_failures_do_not_become_discrepancies(self):
        results = [dict(status='COMPILE_FAIL', optimization='2'),
                   dict(status='TIMEOUT', optimization='0'),
                   dict(status='WRONG_RESULT', optimization='2', host='PASS', vectors=[dict(status='WRONG_RESULT', input=[1, 2, 3])]),
                   dict(status='WRONG_RESULT', optimization='0', host_failed_input=[4, 5, 6])]
        self.assertEqual(discrepancies(results), {('2', 'target', (1, 2, 3)), ('0', 'host', (4, 5, 6))})
