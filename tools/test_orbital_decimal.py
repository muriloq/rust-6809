#!/usr/bin/env python3
"""Check native decimal conversion, field guards, ABI and stack in XRoar."""
import argparse
import json
import os
from pathlib import Path
import random

from bench_measure import delta_cycles, ticks
from benchmark_orbital_blitters import calibrate
from coco import CoCo
from orbital_artifact import disk_path
from smoke import symbols
from std_disk_gate import prepare, release
from test_orbital_patrol import Session, game_start

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--build', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    os.environ['XROAR'] = str(ROOT / '.tools/xroar-input/bin/xroar')
    disk = args.output / 'decimal.dsk'
    disk.write_bytes(prepare(disk_path(args.build).read_bytes()))
    labels = symbols(args.build / 'game/program.map')
    values = {0, 1, 999_999, 65_535, 65_536, 65_537}
    for place in (1, 10, 100, 1_000, 10_000, 100_000):
        for digit in range(1, 10):
            values.update(n for n in (place * digit - 1, place * digit, place * digit + 1)
                          if n <= 999_999)
    rng = random.Random(6809)
    values.update(rng.randrange(1_000_000) for _ in range(256))
    samples = []
    with CoCo(disk, args.output / 'xroar.log', pseudo_regs=True) as machine:
        r = machine.remote
        r.sock.settimeout(60)
        release(r)
        game_start(r, labels)
        Session(r, labels, 16).presented()
        calibrate(r)
        saved = r.registers()
        scratch, destination = r.read(0x4400, 256), r.read(0x0e00, 16)
        try:
            for width in range(7):
                for value in sorted(values):
                    packet = bytes([0x0e, 1]) + value.to_bytes(3, 'big') + bytes([width])
                    expected = bytearray([0xa5] * 16)
                    if width:
                        expected[1:1 + width] = f'{value:06}'[-width:].encode()
                    r.write(0x4400, packet)
                    r.write(0x44c0, bytes([0xcc] * 32))
                    r.write(0x44de, saved['pc'].to_bytes(2, 'big'))
                    r.write(0x0e00, bytes([0xa5] * 16))
                    for name, v in [('s', 0x44de), ('x', 0x4400), ('y', 0x1234),
                                    ('u', 0xabcd), ('pc', labels['orbital_decimal'])]:
                        r.set_register(name, v)
                    start = ticks(r)
                    r.until(saved['pc'])
                    cycles = delta_cycles(start, ticks(r))
                    assert r.read(0x0e00, 16) == expected, (value, width)
                    assert r.read(0x4400, 6) == packet[:2] + b'\0\0\0' + packet[5:], (value, width, 'packet')
                    after = r.registers()
                    assert (after['x'], after['y'], after['u'], after['s'], after['dp']) == (0x4400, 0x1234, 0xabcd, 0x44e0, saved['dp'])
                    assert after['cc'] & 0x50 == saved['cc'] & 0x50
                    assert r.read(0x44c0, 21) == bytes([0xcc] * 21), 'stack exceeded eleven bytes including return'
                    samples.append(dict(value=value, width=width, cycles=cycles))
                print('width', width, len(values), 'cases PASS', flush=True)
        finally:
            r.write(0x4400, scratch)
            r.write(0x0e00, destination)
            for name in ('cc', 'a', 'b', 'dp', 'x', 'y', 'u', 's', 'pc'):
                r.set_register(name, saved[name])
    report = dict(status='PASS', cases=len(samples), values=len(values),
                  calibrated_nop_cycles=2, stack_bound_including_return=11,
                  coverage='widths 0..6, decimal carry boundaries, 65535/65536 boundary, deterministic random six-digit values; destination and stack guards, packet remainder, X/Y/U/S/DP and interrupt masks',
                  samples=samples)
    (args.output / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
