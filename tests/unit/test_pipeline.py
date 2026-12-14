import json
import re
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from coco import Remote, RunnerError
from ebdt_disk import disk_image, read_files, offset
from smoke import StageFailure, command, pack_disk, require_capabilities, symbols, validate_decb, validate_result, verified_outcome
from os9 import validate_files, validate_locations


class DiskTests(unittest.TestCase):
    def test_binary_and_basic_roundtrip_across_granule_boundary(self):
        binary = bytes(range(256)) * 11
        original = [("TEST.BIN", 2, 0, binary), ("TEST.BAS", 0, 255, b'10 EXEC\r')]
        image = disk_image(original)
        self.assertEqual(len(image), 161280)
        decoded = read_files(image)
        for name, kind, flag, data in original:
            self.assertEqual((decoded[name]["type"], decoded[name]["ascii"], decoded[name]["data"]),
                             (kind, flag, data))
        self.assertEqual(len(decoded["TEST.BIN"]["granules"]), 2)

    def test_directory_reader_rejects_fat_cycle(self):
        image = bytearray(disk_image([("TEST.BIN", 2, 0, b'x' * 3000)]))
        image[offset(17, 2)] = 0
        with self.assertRaises(AssertionError):
            read_files(image)

    def test_disk_contains_identical_decb_envelope(self):
        data = b'\0' + struct.pack('>HH', 2, 0x4000) + b'\x12\x39' + b'\xff\0\0\x40\0'
        with tempfile.TemporaryDirectory() as tmp:
            binary, disk = Path(tmp) / "test.bin", Path(tmp) / "test.dsk"
            binary.write_bytes(data)
            pack_disk(binary, disk)
            files = read_files(disk.read_bytes())
            self.assertEqual(files["TEST.BIN"]["data"], data)
            limit = int(re.search(rb'CLEAR 200,&H([0-9A-F]+)', files['TEST.BAS']['data'])[1], 16)
            self.assertLess(limit, 0x3df0, 'BASIC must release the lower result guard too')

    def test_rejects_code_in_rom_or_truncated_file(self):
        for data in [b'\0\0\2\x80\0\x12\x39\xff\0\0\x80\0', b'\0\0\2\x40\0\x12']:
            with self.assertRaises(RunnerError):
                validate_decb(data)


class PacketSocket:
    def __init__(self, payload, checksum=None):
        raw = payload.encode()
        self.data = bytearray(b'+' + b'$' + raw + b'#' + (checksum or f'{sum(raw)&255:02x}'.encode()))
        self.sent = []

    def recv(self, size):
        chunk = bytes(self.data[:size]); del self.data[:size]
        return chunk

    def sendall(self, data):
        self.sent.append(data)


class ProtocolTests(unittest.TestCase):
    def test_coco3_target_description_spans_multiple_packets(self):
        xml = '<target><feature name="gime">' + ''.join(
            f'<reg name="register{i}" bitsize="16"/>' for i in range(70)) + '</feature></target>'
        packets = ['S02', 'S05'] + [('m' if i + 1024 < len(xml) else 'l') + xml[i:i+1024]
                            for i in range(0, len(xml), 1024)]
        sock = PacketSocket('')
        sock.data = bytearray().join(PacketSocket(packet).data for packet in packets)
        sock.settimeout = lambda *_: None
        sock.setsockopt = lambda *_: None
        with patch('coco.socket.create_connection', return_value=sock):
            remote = Remote(1234)
        self.assertEqual(remote.regs['register69'], (69, 16))
        self.assertTrue(sock.sent[2].startswith(b'$s#'), 'attach must wait for a CPU step acknowledgement')
        self.assertTrue(any(b'target.xml:400,400' in packet for packet in sock.sent))

    def test_attach_status_is_not_a_single_step_acknowledgement(self):
        sock = PacketSocket('')
        sock.data = bytearray().join(PacketSocket(packet).data for packet in ['S02', 'S02'])
        sock.settimeout = lambda *_: None
        sock.setsockopt = lambda *_: None
        with patch('coco.socket.create_connection', return_value=sock):
            with self.assertRaisesRegex(RunnerError, 'synchronization'):
                Remote(1234)

    def test_checksum_and_run_length_decoding(self):
        remote = Remote.__new__(Remote)
        remote._rx = b''; remote._rx_offset = 0
        remote.sock = PacketSocket('a* ')  # repeat a three more times
        self.assertEqual(remote.response(), 'aaaa')
        self.assertEqual(remote.sock.sent, [b'+'])

    def test_corrupt_packet_is_not_a_result(self):
        remote = Remote.__new__(Remote)
        remote._rx = b''; remote._rx_offset = 0
        remote.sock = PacketSocket('OK', b'00')
        with self.assertRaises(RunnerError):
            remote.response()
        self.assertEqual(remote.sock.sent, [b'-'])

    def test_missing_result_does_not_count_as_completion(self):
        remote = Remote.__new__(Remote)
        remote.command = lambda _: 'S05'
        remote.breakpoint = lambda *_: None
        remote.registers = lambda: {'pc': 0x1234}
        with self.assertRaises(RunnerError):
            remote.until(0x4000)


class RunnerTests(unittest.TestCase):
    def test_level_two_zero_page_and_physical_relocation(self):
        prefix = bytes.fromhex('0000000874e00d')
        first = prefix + bytes([10, 62, 62, 62, 62, 62, 62, 16])
        second = prefix + bytes([12, 62, 62, 62, 62, 62, 62, 18])
        normal = validate_locations(first * 2, level=2)
        moved = validate_locations(second * 2, level=2)
        self.assertEqual((normal['data_base'], normal['code_entry']), (moved['data_base'], moved['code_entry']))
        self.assertEqual(normal['physical_data'], 10 * 8192)
        self.assertNotEqual(normal['physical_code'], moved['physical_code'])
        self.assertNotEqual(normal['physical_data'], moved['physical_data'])
        with self.assertRaises(RunnerError):
            validate_locations(first + second, level=2)
        with self.assertRaises(RunnerError):
            validate_locations(bytes.fromhex('0000000874e00d') * 2)

    def test_os9_rejects_changed_stack_or_invalid_process_page(self):
        snapshot = bytes.fromhex('1b001b2370820d')
        self.assertEqual(validate_locations(snapshot * 2)['data_base'], 0x1b00)
        with self.assertRaises(RunnerError):
            validate_locations(snapshot + bytes.fromhex('1b001b236e820d'))
        with self.assertRaises(RunnerError):
            validate_locations(bytes.fromhex('1b001c2370820d') * 2)

    def test_os9_correct_output_with_failed_child_is_not_a_pass(self):
        result = validate_files((42).to_bytes(4, 'big'), b'EXIT\0\x01', b'DONE \r', {'expected': 42})
        self.assertFalse(result['verified'])
        self.assertEqual(result['status'], 'PANIC_OR_TRAP')

    def test_os9_requires_child_exit_completion_and_exact_result(self):
        self.assertTrue(validate_files(b'\0\0\0*', b'EXIT\0\0', b'DONE \r', {'expected': 42})['verified'])
        self.assertFalse(validate_files(b'\0\0\0+', b'EXIT\0\0', b'DONE \r', {'expected': 42})['verified'])
        with self.assertRaises(TimeoutError):
            validate_files(b'\0\0\0*', b'EXIT\0\0', b'', {'expected': 42})
        with self.assertRaises(RunnerError):
            validate_files(b'\0\0\0*', b'EXIT\x01\xd8', b'DONE \r', {'expected': 42})
        with self.assertRaises(RunnerError):
            validate_files(b'\0\0*', b'EXIT\0\0', b'DONE \r', {'expected': 42})

    def test_os9_panic_requires_marker_and_matching_exit_status(self):
        vector = {'expected': None, 'expected_status': 'PANIC_OR_TRAP'}
        self.assertTrue(validate_files(b'PNIC', b'EXIT\0e', b'DONE \r', vector)['verified'])
        self.assertFalse(validate_files(b'', b'EXIT\0e', b'DONE \r', vector)['verified'])

    def test_unrelated_cpu_trap_does_not_satisfy_expected_rust_panic(self):
        expected = {"expected_status": "PANIC_OR_TRAP"}
        self.assertFalse(verified_outcome({"status": "PANIC_OR_TRAP"}, expected))
        self.assertTrue(verified_outcome({"status": "PANIC_OR_TRAP", "panic_handler_reached": True}, expected))

    def test_undeclared_target_feature_is_unsupported(self):
        with self.assertRaises(StageFailure) as failure:
            require_capabilities({"requires": ["allocation"]}, "rom")
        self.assertEqual(failure.exception.status, "UNSUPPORTED")

    def test_wrong_output_and_stale_vector_are_not_passes(self):
        memory = bytearray(16)
        memory[:2] = b'\x60\x0d'
        memory[10:12] = b'\0\1'
        memory[12:16] = (42).to_bytes(4, 'big')
        self.assertEqual(validate_result(memory, 1, 42), (42, 'PASS'))
        self.assertEqual(validate_result(memory, 1, 43), (42, 'WRONG_RESULT'))
        with self.assertRaises(RunnerError):
            validate_result(memory, 2, 42)
        with self.assertRaises(RunnerError):
            validate_result(bytes(16), 1, 0)

    def test_compile_and_timeout_failures_remain_distinct(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / 'log'
            with self.assertRaises(StageFailure) as failure:
                command([sys.executable, '-c', 'raise SystemExit(3)'], log, 'COMPILE_FAIL')
            self.assertEqual(failure.exception.status, 'COMPILE_FAIL')
            with self.assertRaises(StageFailure) as failure:
                command([sys.executable, '-c', 'while True: pass'], log, 'COMPILE_FAIL', timeout=0.1)
            self.assertEqual(failure.exception.status, 'TIMEOUT')

    def test_lld_map_symbol_addresses(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'map'
            path.write_text(' VMA LMA Size Align Out In Symbol\n 4000 4000 0 1 inputs_ready\n')
            self.assertEqual(symbols(path)['inputs_ready'], 0x4000)


if __name__ == '__main__':
    unittest.main()
