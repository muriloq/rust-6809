import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from profile_os9_parser import instrument, intervals


class ParserTiming(unittest.TestCase):
    def packet(self, start, end):
        return b'P64T' + bytes(start + end) + b'P64T'

    def test_interval_and_midnight(self):
        data = self.packet([126, 12, 14, 12, 5, 1], [126, 12, 14, 12, 7, 3])
        self.assertEqual(intervals(data, 1)[0]['elapsed_guest_seconds'], 122)
        data = self.packet([126, 12, 14, 23, 59, 59], [126, 12, 15, 0, 0, 2])
        self.assertEqual(intervals(data, 1)[0]['elapsed_guest_seconds'], 3)

    def test_subsecond_is_not_invented_precision(self):
        t = [126, 12, 14, 12, 0, 0]
        self.assertEqual(intervals(self.packet(t, t), 1)[0]['elapsed_guest_seconds'], 0)

    def test_malformed_measurement_is_rejected(self):
        data = self.packet([126, 12, 14, 12, 0, 0], [126, 12, 14, 12, 1, 0])
        for wrong in [data[:-1], b'xxxx' + data[4:], data + b'\0', data[:7] + b'\xff' + data[8:]]:
            with self.subTest(packet=wrong), self.assertRaises(ValueError):
                intervals(wrong, 1)

    def test_instrumentation_retains_inputs_and_assertions(self):
        root = Path(__file__).resolve().parents[2]
        source = (root / 'tests/std/float_parse_boundaries64.rs').read_text()
        diagnostic, vectors = instrument(source)
        self.assertEqual(len(vectors), 21)
        self.assertIn('2.225073858507201e-308', vectors)
        self.assertIn('let offset=(support::input() as usize).wrapping_sub(75);', diagnostic)
        self.assertIn('assert!(actual==*expected,"decimal vector {}: bits {:x}",index,actual);', diagnostic)
        self.assertEqual(diagnostic.count('coco_parser_mark('), 3)
        with self.assertRaises(ValueError):
            instrument(source.replace('fn main(){', 'fn main() {'))
