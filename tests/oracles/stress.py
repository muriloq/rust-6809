"""Independent integer oracles for the committed stress vectors.

Run with Python to audit literals. This never rewrites expected outputs.
Memory cases return zero only after their Rust bodies verify every byte.
"""
import json
from pathlib import Path

MASK = 0xffffffff


def rol(x, n, width=32):
    n %= width
    return ((x << n) | (x >> (width - n))) & ((1 << width) - 1)


def live(a, b, i):
    return rol((((a << 16) | b) + i * 0x01010101) & MASK, i) & [255, 65535, MASK][i % 3]


def expected(name, a, b, c):
    if name == 'abi_register_pressure':
        return live(a, b, c & 15)
    if name == 'abi_helper_clobber':
        q, r = divmod(((0xffff0000 | a) * (0x01010000 | b)) & MASK, b | 1)
        return ((live(a, b, (c ^ q ^ r) & 15) + rol(q, 7)) & MASK) ^ r
    if name == 'abi_large_frame':
        index = [0, 15, 16, 127, 128, 191, 0, 1, 112, 113, 128, 129][c % 12]
        return (a + index * 37) & 255
    if name == 'abi_stack_balance':
        return 0x600d
    if name in ('flow_phi_swap', 'flow_phi_rotate'):
        x, y, z = a, b, a ^ b ^ 0xa55a
        for i in range(c & 31):
            if name.endswith('swap'):
                x, y = y, x
            else:
                x, y, z = y, z, x
            x = (x + (i ^ 0x101)) & 65535
            y = rol(y, 3, 16) ^ x
            if name.endswith('rotate'):
                z = rol((z - y) & 65535, 1, 16)
        if name.endswith('swap'):
            return x << 16 | y
        values = [x, y, z]
        selector = (c >> 5) % 3
        return values[selector] << 16 | values[(selector + 1) % 3]
    if name in ('memory_overlap', 'memory_page_crossing'):
        return 0
    if name == 'memory_static_relocation':
        value = ((rol((0x1234 + a) & 65535, 3, 16) + b) & 65535) ^ c
        return value << 16 | (0x1234 ^ 0x44)
    if name == 'kernel_crc16':
        data = b'123456789'[:b % 10] if not c & 1 else bytes((i ^ c) & 255 for i in range(b % 257))
        crc = 65535 ^ a
        for byte in data:
            crc ^= byte << 8
            for _ in range(8):
                crc = ((crc << 1) ^ (0x1021 if crc & 0x8000 else 0)) & 65535
        return crc
    raise ValueError(name)


def audit():
    cases = json.loads((Path(__file__).resolve().parents[1] / 'cases.json').read_text())
    count = 0
    for case in cases:
        if 'stress' not in case.get('groups', []):
            continue
        for vector in case['vectors']:
            value = expected(case['id'], *vector['input'])
            assert value == vector['expected'], (case['id'], vector, value)
            count += 1
    assert expected('kernel_crc16', 0, 9, 0) == 0x29b1
    return count


if __name__ == '__main__':
    print(f'PASS {audit()} committed stress vector literals')
