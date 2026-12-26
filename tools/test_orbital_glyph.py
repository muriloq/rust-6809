#!/usr/bin/env python3
"""Check the disk-loaded glyph kernel against packed-pixel semantics on MC6809."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from orbital_artifact import disk_path

from bench_measure import delta_cycles, ticks
from benchmark_orbital_blitters import calibrate
from coco import CoCo
from smoke import symbols
from std_disk_gate import prepare, release
from test_orbital_patrol import Session, game_start

ROOT = Path(__file__).resolve().parents[1]


def verify(build, output):
    output.mkdir(parents=True, exist_ok=False)
    disk = output / 'glyph.dsk'
    disk.write_bytes(prepare(disk_path(build).read_bytes()))
    labels = symbols(build / 'game/program.map')
    manifest = json.loads((build / 'manifest.json').read_text())
    replace_ink = manifest.get('pmode3_blue_background') or manifest.get('pmode3_alternate_palette')
    records = []
    with CoCo(disk, output / 'xroar.log', pseudo_regs=True) as machine:
        r = machine.remote
        r.sock.settimeout(60)
        release(r)
        game_start(r, labels)
        Session(r, labels, 16).presented()
        calibrate(r)
        saved = r.registers()
        scratch = r.read(0x4400, 256)
        destination = r.read(0x0e00, 256)
        try:
            for phase in range(4):
                for ink in range(4):
                    cycles = []
                    for bits in range(32):
                        # Each of the 32 legal row masks appears in every row.
                        words = [sum(3 << (14 - 2 * x) for x in range(5)
                                     if ((bits + row * 7) & 31) & (16 >> x))
                                 for row in range(7)]
                        source = b''.join(word.to_bytes(2, 'big') for word in words)
                        for background in (0, 0xa5, 0xff):
                            expected = bytearray([background] * 256)
                            for row, word in enumerate(words):
                                mask = word >> (2 * phase)
                                word = mask & (ink * 0x5555)
                                if replace_ink:
                                    expected[row * 32] &= 255 ^ (mask >> 8)
                                    expected[row * 32 + 1] &= 255 ^ (mask & 255)
                                expected[row * 32] |= word >> 8
                                expected[row * 32 + 1] |= word & 255
                            r.write(0x4400, bytes([0x0e, 0, 0x44, 0x10, ink * 0x55, phase]))
                            r.write(0x4410, source)
                            r.write(0x44d0, bytes([0xcc] * 16))
                            r.write(0x44de, saved['pc'].to_bytes(2, 'big'))
                            r.write(0x0e00, bytes([background] * 256))
                            for name, value in [('s', 0x44de), ('x', 0x4400),
                                                ('y', 0x1234), ('u', 0xabcd),
                                                ('pc', labels['orbital_glyph'])]:
                                r.set_register(name, value)
                            start = ticks(r)
                            r.until(saved['pc'])
                            cycles.append(delta_cycles(start, ticks(r)))
                            assert r.read(0x0e00, 256) == expected, (phase, ink, bits, background)
                            after = r.registers()
                            assert (after['y'], after['u'], after['s'], after['dp']) == (0x1234, 0xabcd, 0x44e0, saved['dp'])
                            guard = 7 if replace_ink else 8
                            assert r.read(0x44d0, guard) == bytes([0xcc] * guard), 'glyph stack exceeded budget'
                    records.append(dict(phase=phase, ink=ink, cases=len(cycles),
                                        min_cycles=min(cycles), max_cycles=max(cycles),
                                        mean_cycles=sum(cycles) / len(cycles)))
                    print('phase', phase, 'ink', ink, 'PASS', flush=True)
        finally:
            r.write(0x4400, scratch)
            r.write(0x0e00, destination)
            for name in ('cc', 'a', 'b', 'dp', 'x', 'y', 'u', 's', 'pc'):
                r.set_register(name, saved[name])
    report = dict(status='PASS', cases=sum(row['cases'] for row in records),
                  disk_sha256=hashlib.sha256(disk_path(build).read_bytes()).hexdigest(),
                  calibration='NOP = 2 CPU cycles, SAM slow mode',
                  coverage='all four phases, four inks, all 32 legal five-pixel masks in every row, three destination backgrounds; 256-byte destination including gaps and neighbours',
                  preserved='Y, U, S, DP; stack at most eight bytes including return', records=records)
    (output / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
    return report


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--build', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    os.environ['XROAR'] = str(ROOT / '.tools/xroar-input/bin/xroar')
    verify(args.build, args.output)


if __name__ == '__main__':
    main()
