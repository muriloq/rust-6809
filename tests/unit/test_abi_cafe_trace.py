"""Checks for the ABI Cafe debugger trace protocol and case selection."""
from pathlib import Path
from struct import pack
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from coco import RunnerError
from test_abi_cafe import decode_trace, select


def record(kind, side, index, data=b""):
    return pack(">BBHH", kind, side, index, len(data)) + data


class AbiCafeProtocolTests(unittest.TestCase):
    case = {"test": "u16", "function": "roundtrip", "index": 258, "fields": [0]}

    def setUp(self):
        self.caller = record(0, 0, 258) + record(1, 0, 0, b"\x12\x34")
        self.callee = record(0, 1, 258) + record(1, 1, 0, b"\x56\x78")

    def test_preserves_big_endian_target_values_for_upstream_checker(self):
        observed = decode_trace(self.caller + self.callee, self.case)
        self.assertEqual(observed, {"index": 258, "caller": {0: [0x12, 0x34]},
                                    "callee": {0: [0x56, 0x78]}})

    def test_rejects_missing_duplicate_and_truncated_records(self):
        for invalid in (self.caller, self.caller + self.callee[:-1],
                        self.caller + self.callee + record(1, 1, 0, b"\x56\x78"),
                        self.caller + record(0, 1, 259)):
            with self.subTest(trace=invalid), self.assertRaises(RunnerError):
                decode_trace(invalid, self.case)

    def test_case_selector_matches_suite_or_function(self):
        self.assertTrue(select(self.case, ["u16"]))
        self.assertTrue(select(self.case, ["u16::round*"]))
        self.assertFalse(select(self.case, ["u16::other", "u32"]))


if __name__ == "__main__":
    unittest.main()
