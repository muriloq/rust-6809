import sys
from pathlib import Path
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from bench_measure import delta_cycles,trace_stack
from coco import RunnerError


class MeasurementTests(unittest.TestCase):
    def test_master_ticks_are_converted_and_wrap_at_32_bits(self):
        self.assertEqual(delta_cycles(1000,1400),25)
        self.assertEqual(delta_cycles(0xfffffff0,0x10),2)
        with self.assertRaises(RunnerError):delta_cycles(0,17)

    def test_stack_depth_includes_return_and_nested_allocations(self):
        trace='c000| 34 60 pshs y,u cc=50 s=3cfa\nc002| 32 e9 ff7f leas -129,s cc=50 s=3c79\nc006| 35 e0 puls y,u,pc cc=50 s=3d00\n'
        r=trace_stack(trace,0x3d00,0x3cfe)
        self.assertEqual(r['peak_stack_bytes_including_return'],135)
        self.assertEqual(r['trace_instructions'],3)
        with self.assertRaises(RunnerError):trace_stack('',0x3d00,0x3cfe)
        with self.assertRaises(RunnerError):trace_stack('c000| nop s=3400\n',0x3d00,0x3cfe)
        # A single large downward adjustment can wrap past zero without ever
        # recording a low address. It must not look like a two-byte frame.
        with self.assertRaises(RunnerError):trace_stack('c000| leas -32768,s s=bcfe\n',0x3d00,0x3cfe)
