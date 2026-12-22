#!/usr/bin/env python3
"""Verify split NTSC opening fields, DAC cadence, and the title handoff."""

import argparse
import json
import os
import statistics
from pathlib import Path

from bench_measure import delta_cycles, monitor, ticks
from coco import CoCo
from ebdt_disk import disk_image, read_files
from smoke import symbols
from std_disk_gate import prepare, release
from test_orbital_patrol import Session, TITLE, WAVE, key

ROOT = Path(__file__).resolve().parents[1]
TRACE_RECORD = 777  # scanline index, 744 digital pixels, and 32 fetched bytes
TRACE_FIELD = TRACE_RECORD * 192


def raster_phases(path, bitmap):
    trace = path.read_bytes()
    starts = [i for i in range(0, len(trace), TRACE_RECORD)
              if trace[i] == 0 and i + TRACE_FIELD <= len(trace)]
    assert len(starts) >= 2
    phases = []
    for start in starts[-2:]:
        field = trace[start:start + TRACE_FIELD]
        assert field[::TRACE_RECORD] == bytes(range(192))
        rows = [field[i-32:i] for i in range(TRACE_RECORD, TRACE_FIELD+1, TRACE_RECORD)]
        scene = b''.join(rows[:142])
        phases.append(next((phase for phase in (0,1)
                            if scene == bitmap[phase*32:(phase+142)*32]), None))
        assert b''.join(rows[144:]) == bitmap[144*32:192*32], 'PMODE 4 footer moved'
        assert set(field[144*TRACE_RECORD+121:144*TRACE_RECORD+633]) == {8}
    assert set(phases) == {0,1}, phases
    return phases


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--input', choices=('space','right-fire','left-fire'), required=True)
    parser.add_argument('--raster-verify', action='store_true', help='requires the raster-patched XRoar')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    os.environ.setdefault('XROAR', str(ROOT/'.tools/xroar-input/bin/xroar'))
    raster = args.output.resolve()/'raster.bin'
    if args.raster_verify:
        os.environ['TINY_RASTER_TRACE'] = str(raster)
    files = read_files((args.build/'orbital-patrol.dsk').read_bytes())
    disk = args.output/'test.dsk'
    files['TEST.BAS']['data'] = b'10 RUN "DEMO"\r'
    disk.write_bytes(prepare(disk_image([(name, item['type'], item['ascii'], item['data'])
                                        for name,item in files.items()])))
    bitmap = files['OPENING.BIN']['data'][5:-5]
    intro = symbols(args.build/'intro.map')
    labels = symbols(args.build/'game/program.map')
    mode = json.loads((args.build/'manifest.json').read_text())['mode']
    with CoCo(disk,args.output/'xroar.log','decb',pseudo_regs=True) as machine:
        remote = machine.remote
        remote.sock.settimeout(25)
        release(remote)
        phases, stamp = [], []
        for i in range(6):
            remote.until(intro['orbital_opening_field'])
            if i == 0:
                assert remote.read(0x0fe0,len(bitmap)) == bitmap
            regs = remote.registers()
            assert regs['sam'] & 7 == 6
            assert ((regs['sam'] >> 3) & 127) * 512 == 0x1000
            assert remote.read(0xff22,1)[0] & 0xf8 == 8
            phases.append(remote.read(intro['orbital_opening_delay'],1)[0])
            stamp.append(ticks(remote))
        assert phases == [68,71,68,71,68,71], phases
        interval = [delta_cycles(a,b) for a,b in zip(stamp,stamp[1:])]
        assert all(14680 <= cycles <= 15200 for cycles in interval), interval
        assert all(abs(a+b-29868) < 45 for a,b in zip(interval,interval[1:])), interval
        fetched_phases = raster_phases(raster, bitmap) if args.raster_verify else None
        samples, writes = [], []
        for _ in range(48):
            remote.until(intro['orbital_opening_audio'])
            assert remote.registers()['cc'] & 0x50 == 0x50
            samples.append(remote.registers()['a'] >> 2)
            writes.append(ticks(remote))
        cadence = [delta_cycles(a,b) for a,b in zip(writes,writes[1:])]
        assert len(set(samples)) >= 5 and statistics.median(cadence) == 285, (samples,cadence)
        if args.input == 'space':
            key(remote,32)
        else:
            button = 1 if args.input == 'right-fire' else 2
            assert not monitor(remote,f'input buttons {button}')
        remote.until(labels['_start'])
        game = Session(remote,labels,32 if mode.startswith('sg24') else 16)
        assert game.presented()[0] == TITLE
        assert game.step()[0] == TITLE
        if args.input == 'space':
            key(remote,32,0)
        else:
            assert not monitor(remote,'input buttons 0')
        assert game.step()[0] == TITLE
        assert game.pulse(32)[0] == WAVE
    print(mode,args.input,'PASS',phases,fetched_phases)
    (args.output/'summary.json').write_text(json.dumps(dict(mode=mode,input=args.input,phase_delays=phases,
        field_cycles=interval,fetched_phases=fetched_phases,opening_sample_cycles=cadence,
        first_state='Title'),indent=2)+'\n')


if __name__ == '__main__':
    main()
