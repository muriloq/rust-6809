#!/usr/bin/env python3
"""Verify split NTSC opening fields, DAC cadence, and the title handoff."""

import argparse
import json
import os
import statistics
from pathlib import Path
from orbital_artifact import disk_path, launch_name

from bench_measure import delta_cycles, monitor, ticks
from coco import CoCo
from ebdt_disk import disk_image, read_files
from pack_orbital_art import pack
from smoke import symbols
from std_disk_gate import prepare, release
from test_orbital_patrol import framebuffer_palette, Session, TITLE, WAVE, DYING, key, front, logical_pixel, swap_artifact_phase

ROOT = Path(__file__).resolve().parents[1]
TRACE_RECORD = 777  # scanline index, 744 digital pixels, and 32 fetched bytes
TRACE_FIELD = TRACE_RECORD * 192


def raster_phases(path, bitmap, semigraphics):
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
        phase = next((offset for offset in (0,1)
                      if scene == bitmap[offset*32:(offset+142)*32]), None)
        phases.append(phase)
        if semigraphics:
            assert phase is not None
            assert b''.join(rows) == bitmap[phase*32:(phase+192)*32]
            for y in range(144,192):
                row = field[y*TRACE_RECORD:(y+1)*TRACE_RECORD]
                expected = bytearray([8])*120
                for cell in rows[y]:
                    assert cell & 128 and ((cell >> 2) & 3) == (cell & 3), (y, cell)
                    color = (cell >> 4) & 7
                    expected.extend(bytes([color if cell & 2 else 8])*8)
                    expected.extend(bytes([color if cell & 1 else 8])*8)
                expected.extend(bytes([8])*112)
                assert row[1:745] == expected, ('semigraphics footer', y)
                assert set(row[601:745]) == {8}, ('right gutter and overscan', y)
            continue
        assert b''.join(rows[144:]) == bitmap[144*32:192*32], 'PMODE 4 footer moved'
        for y in range(144,192):
            row = field[y*TRACE_RECORD:(y+1)*TRACE_RECORD]
            assert set(row[1:121]) == set(row[633:745]) == {8}, ('overscan', y)
            packed = bytes(32) if y in (144,145,191) else b'\0' + rows[y][1:]
            expected = bytes(4 if byte & (128 >> bit) else 8
                             for byte in packed for bit in range(8) for _ in range(2))
            assert row[121:629] == expected[:-4], ('active footer pixels', y)
            # The A/G transition may shade the last two active pixels.
            assert set(row[629:633]) <= {8, 10}, ('right edge', y)
        seam = field[143*TRACE_RECORD+121:143*TRACE_RECORD+633]
        assert not set(seam) & {9, 10}, 'colored seam above footer'
    assert set(phases) == {0,1}, phases
    return phases


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--input', choices=('space','right-fire','left-fire'), required=True)
    parser.add_argument('--raster-verify', action='store_true', help='requires the raster-patched XRoar')
    parser.add_argument("--physical-down", action="store_true", help="requires the XRoar scan monitor command")
    parser.add_argument('--warm-reset', action='store_true', help='exercise the Color BASIC reset vector and PMODE 4 phase handoff')
    parser.add_argument('--soak-fields', type=int, default=24,
                        help='additional fields to verify after the initial six')
    args = parser.parse_args()
    if args.soak_fields < 4:
        parser.error('--soak-fields needs at least four fields to cover the next drum hit')
    manifest = json.loads((args.build / "manifest.json").read_text())
    if not manifest.get("wobble_opening", bool(manifest.get("opening_footer"))):
        parser.error('this test needs an Orbital Patrol disk with the Wobblemode cover enabled')
    args.output.mkdir(parents=True, exist_ok=False)
    os.environ.setdefault('XROAR', str(ROOT/'.tools/xroar-input/bin/xroar'))
    raster = args.output.resolve()/'raster.bin'
    if args.raster_verify:
        os.environ['TINY_RASTER_TRACE'] = str(raster)
    files = read_files(disk_path(args.build).read_bytes())
    disk = args.output/'test.dsk'
    files['TEST.BAS']['data'] = f'10 RUN "{launch_name(files)}"\r'.encode()
    disk.write_bytes(prepare(disk_image([(name, item['type'], item['ascii'], item['data'])
                                        for name,item in files.items()])))
    bitmap = files['OPENING.BIN']['data'][5:-5]
    intro = symbols(args.build/'intro.map')
    labels = symbols(args.build/'game/program.map')
    mode = manifest["mode"]
    pixel_mode = framebuffer_palette(manifest)
    phase_reset = manifest.get("artifact_phase_reset", False)
    square = manifest.get("square_music", False)
    triangle = manifest.get("triangle_music", False) or manifest.get("wavetable_music", False) or square
    if manifest.get("timpani_pcm"):
        assert 'orbital_timpani_mix' in intro and 'orbital_timpani_mix' in labels
    semigraphics = manifest.get("opening_footer") == "semigraphics"
    banking = manifest.get('ship_poses') == 11
    ship_y = 162 - max(32, manifest.get('ship_size', 16) * manifest["sprite_row_repeat"])
    with CoCo(disk,args.output/'xroar.log','decb',pseudo_regs=True) as machine:
        remote = machine.remote
        remote.sock.settimeout(25)
        release(remote)
        remote.until(intro['orbital_opening'])
        reset_state = remote.read(0x0071, 3)
        if args.warm_reset:
            remote.until(intro['orbital_opening_field'])
            for reset in range(3 if phase_reset else 2):
                assert remote.read(0x0071, 3) == b'\x55' + intro['orbital_opening_reset'].to_bytes(2, 'big')
                reboot = int.from_bytes(remote.read(0xfffe, 2), 'big')
                remote.set_register('pc', reboot)
                remote.until(intro['orbital_opening_reset'])
                remote.until(intro['orbital_opening_field'])
                assert remote.read(0x0fe0, len(bitmap)) == bitmap
                assert remote.read(intro['orbital_opening_delay'], 1) == bytes([68])
                if phase_reset:
                    assert remote.read(0x4c7f,1)[0] == (reset+1)%2
        phases, stamp = [], []
        for i in range(6):
            if i != 0 or not args.warm_reset:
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
        samples, writes = [], []
        for _ in range(200):
            remote.until(intro['orbital_opening_audio'])
            assert remote.registers()['cc'] & 0x50 == 0x50
            samples.append(remote.registers()['a'] >> 2)
            writes.append(ticks(remote))
        cadence = [delta_cycles(a,b) for a,b in zip(writes,writes[1:])]
        assert len(set(samples)) >= (2 if square else 5) and statistics.median(cadence) == (342 if triangle else 285), (samples,cadence)
        # A new score event can update several voices. Verify every
        # field across score boundaries, including the wrap in a long run.
        remote.until(intro['orbital_opening_field'])
        phase = remote.read(intro['orbital_opening_delay'], 1)[0]
        previous = ticks(remote)
        for i in range(args.soak_fields):
            remote.until(intro['orbital_opening_field'])
            now = ticks(remote)
            period = delta_cycles(previous, now)
            expected = interval[(i + phases.index(phase)) % 2]
            assert abs(period - expected) <= 2, ('score raster drift', i, period, expected)
            previous = now
        fetched_phases = raster_phases(raster, bitmap, semigraphics) if args.raster_verify else None
        if args.input == 'space':
            key(remote,32)
        else:
            button = 1 if args.input == 'right-fire' else 2
            assert not monitor(remote,f'input buttons {button}')
        remote.until(labels['_start'])
        assert remote.read(0x0071, 3) == reset_state
        regs = remote.registers()
        assert regs['sam'] & 7 == 0 and ((regs['sam'] >> 3) & 127)*512 == 0x0e00
        assert remote.read(0x0e00,512) == bytes([0x80])*512
        game = Session(remote,labels,32 if mode.startswith('sg24') else manifest.get('ship_size', 16))
        assert game.presented()[0] == TITLE
        if phase_reset:
            phase = int(args.warm_reset)
            assert remote.read(0x4c7f,1) == bytes([phase])
            art = pack('pmode4')
            if banking:
                art = art[:-128]
            assert remote.read(labels['orbital_pmode4_art'],len(art)) == (swap_artifact_phase(art) if phase else art)
            title = remote.read(front(remote),6144)
            assert (0xaa if phase else 0x55) in title[17*32:33*32]
        remote.until(labels['orbital_menu_mix'])
        if triangle:
            size = 36 if manifest.get('timpani_pcm') else 28
            handoff = remote.read(0x4c50, size+1)
            assert handoff[0] == 0 and handoff[1:] == remote.read(remote.registers()['x'], size)
        else:
            handoff = remote.read(0x4c60, 11)
            assert handoff[0] == 0
            packet = remote.read(remote.registers()['x'], 10)
            for i, base in enumerate([labels['orbital_drum_samples']]*3 + [labels['orbital_drum_score']]):
                assert int.from_bytes(packet[2*i:2*i+2], 'big') - base == int.from_bytes(handoff[1+2*i:3+2*i], 'big')
            assert packet[8] == handoff[9] and packet[9] == handoff[10] | 0x80
            assert int.from_bytes(handoff[7:9], 'big') >= 2
        assert game.presented()[0] == TITLE
        if args.input == 'space':
            key(remote,32,0)
        else:
            assert not monitor(remote,'input buttons 0')
        assert game.step()[0] == TITLE
        wave = game.pulse(32)
        assert wave[0] == WAVE and wave[7] == 0
        # The first shot comes after the wave's entry delay; subsequent
        # silent volleys fire both cannons every eight updates without input.
        for _ in range(17):
            assert game.step()[7] == 0
        shot = game.step()
        assert shot[7] == 2 and shot[43] > shot[44] and shot[29] == 0
        for _ in range(7):
            idle = game.step()
        assert idle[7] == 0
        wave = game.step()
        assert wave[7] == 2 and wave[43:45] == shot[43:45] and wave[29] == 0
        controls = ["scan 44", "key 115"] if args.physical_down else ["key 115"]
        for control in controls:
            assert not monitor(remote, f"input {control} 1")
            matrix = [int(cell, 16) for cell in monitor(remote, "input matrix").split()]
            column, bit = (4, 8) if control.startswith("scan") else (3, 1)
            assert matrix[column] & bit == 0, matrix
            active = game.step()
            assert active[1] == wave[1] - 1 and active[30] & 32, active.hex()
            assert active[3] == wave[3]
            video = remote.read(front(remote), 6144)
            assert any(logical_pixel(video, (ship_y-8)*32, x, pixel_mode)
                       for x in range(active[3], active[3]+game.ship_width))
            assert not monitor(remote, f"input {control} 0")
            wave = game.step()
            assert wave[1] == active[1] and not wave[30] & 32, wave.hex()
        remote.write(int.from_bytes(wave[18:20], 'big'), b'\x01')
        death = game.pulse(ord('s'))
        assert death[0] == DYING and death[1] == 0 and death[30] & 64, death.hex()
        video = remote.read(front(remote), 6144)
        assert any(logical_pixel(video, y*32, x, pixel_mode)
                   for y in range(ship_y,162) for x in range(128))
    print(mode,args.input,'PASS',phases,fetched_phases)
    (args.output/'summary.json').write_text(json.dumps(dict(mode=mode,input=args.input,phase_delays=phases,
        field_cycles=interval,soak_fields=args.soak_fields,fetched_phases=fetched_phases,opening_sample_cycles=cadence,
        first_state='Title'),indent=2)+'\n')


if __name__ == '__main__':
    main()
