#!/usr/bin/env python3
"""Check Orbital Patrol from its Disk BASIC image in the XRoar debugger."""
import argparse
import json
import os
from pathlib import Path
import statistics

from convert_orbital_music import SAMPLE_CYCLES, SCORE

from bench_measure import delta_cycles, monitor, ticks
from coco import CoCo
from ebdt_disk import granule_offset, read_files
from pack_orbital_art import pack
from smoke import symbols
from std_disk_gate import prepare, release

ROOT = Path(__file__).resolve().parents[1]
TITLE, WAVE, REFILL, INITIALS, OVER, DYING = range(6)
HUD_ROW = 162
BAR_ROW = HUD_ROW + 14
MARKER_SIZE = 50
STACK_GUARD = 0x44f0


def key(remote, value, on=1):
    result = monitor(remote, f'input key {value} {on}')
    assert not result, result


def front(remote):
    return ((remote.registers()['sam'] >> 3) & 127)*512


def stable_frame(marker):
    # Byte 31 is the progress marker written by the two breakpoint hooks.
    return marker[:31] + marker[32:]


def logical_pixel(data, offset, x, mode):
    byte = data[offset+x//4]
    if mode.startswith('sg24'):
        return bool(byte & (10 if x&2 == 0 else 5))
    return (byte>>(6-2*(x&3)))&3


class Session:
    def __init__(self, remote, labels, ship_width):
        self.remote = remote
        self.labels = labels
        self.ship_width = ship_width

    def presented(self):
        self.remote.until(self.labels['orbital_presented'])
        return self.remote.read(0x4c00,MARKER_SIZE)

    def step(self):
        self.remote.until(self.labels['orbital_drawing'])
        return self.presented()

    def wait(self, state, limit=500):
        for _ in range(limit):
            marker = self.step()
            if marker[0] == state:
                return marker
        raise AssertionError(f'state {state} not reached: {marker.hex()}')

    def pulse(self, value):
        key(self.remote,value)
        frame = self.step()
        key(self.remote,value,0)
        self.step()
        return frame

    def track(self, frame):
        remote = self.remote
        monitor(remote,'input reset')
        if frame[8] != 255:
            offsets = (3*self.ship_width//16, 12*self.ship_width//16)
            delta = min((frame[8] - (frame[3] + cannon) for cannon in offsets), key=abs)
            if delta <= -2:
                key(remote,122)
            if delta >= 2:
                key(remote,120)
        return self.step()


def verify_menu_music(game, state, triangle, violin, square):
    remote = game.remote
    data = SCORE.read_bytes()
    if not triangle:
        base = game.labels['orbital_drum_score']
        bank = game.labels['orbital_drum_samples']
    if violin:
        wave = bytes(int(n) for line in
                     (ROOT/'examples/orbital-patrol/src/violin_wave.inc').read_text().splitlines()
                     if line.startswith('.byte ')
                     for n in line.removeprefix('.byte ').split(','))
        assert len(wave) == 256 and max(wave) == 15 and wave[128] == 8
    elapsed = []
    for row in range(6):
        before = ticks(remote)
        remote.until(game.labels['orbital_menu_mix'])
        packet = remote.read(remote.registers()['x'], 28 if triangle else 10)
        assert remote.read(0xff23, 1)[0] & 0x38 == 0x38
        if row == 0:
            if triangle:
                assert packet[6::7] == bytes([1])*4
                assert len(set(packet[i:i+2] for i in range(4,28,7))) == 4
            else:
                assert int.from_bytes(packet[6:8], 'big') == base
                assert all(int.from_bytes(packet[i:i+2], 'big') == bank for i in (0,2,4))
                assert packet[8] == 1 and data[256] != 0
            samples, cycles = [], []
            for _ in range(32 if triangle else 64):
                remote.until(game.labels['orbital_menu_sample'])
                registers = remote.registers()
                sample = registers['a'] >> 2
                if triangle:
                    phases = remote.read(registers['x'], 28)[::7]
                    if violin:
                        expected = sum(wave[phase ^ 128] for phase in phases)
                    elif square:
                        expected = sum(8 if phase == 0 else 13 if phase < 128 else 3 for phase in phases)
                    else:
                        expected = 2 * sum(min(phase, 255 - phase) >> 4 for phase in phases)
                    assert sample == expected
                samples.append(sample)
                cycles.append(ticks(remote))
            periods = [delta_cycles(a,b) for a,b in zip(cycles,cycles[1:])]
            assert len(set(samples)) >= (2 if square else 5) and max(samples) < 64, samples
            assert statistics.median(periods) == (342 if triangle else SAMPLE_CYCLES), periods
        frame = game.presented()
        assert frame[0] == state and frame[30] == 16, frame.hex()
        elapsed.append(delta_cycles(before,ticks(remote)))
    target = 14934 if triangle else 29868
    assert abs(statistics.median(elapsed)-target) < 1600, elapsed
    # A burst-by-burst mixer clicks when it disconnects and reconnects the
    # DAC. Across steady menu updates the audio-gate register stays untouched.
    assert remote.command('Z2,ff23,1') == 'OK'
    try:
        game.presented()
        game.presented()
    finally:
        remote.command('z2,ff23,1')
    return elapsed


def reset_title(game):
    remote = game.remote
    title = remote.read(front(remote), 6144)
    entry = game.labels['orbital_title_reset']
    assert remote.read(0x0071, 3) == b'\x55' + entry.to_bytes(2, 'big')
    remote.until(game.labels['orbital_menu_sample'])
    # XRoar's debugger exposes the ROM vector even in all-RAM mode.
    # Start at the RAM trampoline explicitly so it maps ROM first.
    remote.set_register('pc', game.labels['orbital_title_reset_ram'])
    remote.until(entry)
    assert game.presented()[0] == TITLE
    assert remote.read(front(remote), 6144) == title


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--build',type=Path,default=ROOT/'build/orbital-patrol')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--write-protected',action='store_true')
    parser.add_argument('--title-reset', action='store_true',
                        help='exercise reset from the banked title and verify the score table')
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    manifest = json.loads((args.build/'manifest.json').read_text())
    mode = manifest['mode']
    ship_step = manifest.get('ship_step', 1)
    alternate = manifest.get('pmode3_alternate_palette', False)
    violin = manifest.get('wavetable_music', False)
    square = manifest.get('square_music', False)
    triangle = manifest.get('triangle_music', False) or violin or square
    sg = mode.startswith('sg24')
    repeat = manifest['sprite_row_repeat']
    ship_width = 32 if sg else 16
    ship_y = HUD_ROW - max(32,16*repeat)
    graphics_bits = {'pmode3':0xe8 if alternate else 0xe0,'pmode4':0xf8}.get(mode,0)
    os.environ['XROAR'] = str(ROOT/'.tools/xroar-input/bin/xroar')
    image = prepare((args.build/'orbital-patrol.dsk').read_bytes())
    disk = args.output/('test.vdk' if args.write_protected else 'test.dsk')
    # The VDK header's bit 0 of byte 10 is the controller write-protect flag.
    protected_header = b'dk\x0c\x00\x10\x10\0\0\x23\x01\x01\0'
    disk.write_bytes(protected_header+image if args.write_protected else image)
    labels = symbols(args.build/'game/program.map')
    progress = []
    with CoCo(disk,args.output/'xroar.log','decb',pseudo_regs=True) as machine:
        remote = machine.remote
        remote.sock.settimeout(20)
        release(remote)
        # Stop below the ROM window before setting any game breakpoints in it.
        remote.until(labels['_start'])
        basic_reset = remote.read(0x0071, 3)
        ram_reset = remote.read(0xfffe, 2)
        game = Session(remote,labels,ship_width)
        frame = game.presented()
        assert frame[0] == TITLE
        if args.title_reset:
            reset_title(game)
            progress.append('warm reset returns from menu audio to the title')
        canary = bytes(range(0xa0,0xb0))
        remote.write(STACK_GUARD,canary)
        title = remote.read(front(remote),6144)
        mode_mask = 0xf8 if alternate or mode == 'pmode4' else 0xf0
        selector = remote.read(0xff22, 1)[0]
        assert selector & mode_mask == graphics_bits, (mode, hex(selector), remote.registers())
        ink = {'pmode3':0xaa if alternate else 0x55, 'pmode4':0x55}.get(mode,0x9f)
        assert ink in title[17*32:33*32], 'missing title ink'
        (args.output/'title.pmode3').write_bytes(title)
        print('title displayed',flush=True)
        idle_gate = remote.read(0xff23, 1)[0] & 0x38
        title_music = verify_menu_music(game, TITLE, triangle, violin, square)
        if mode == 'pmode4':
            assert 0xaa in title[43*32:50*32]
        if sg:
            for y in (38, 49):
                prompt = [byte for byte in title[y*32:(y+10)*32] if byte & 15]
                assert prompt and all(byte & 0xf0 == 0x80 for byte in prompt), prompt
        assert game.pulse(13)[0] == TITLE
        # Every gameplay step expects its own breakpoint. Entry into the
        # menu mixer before score entry would stop it at the wrong PC.
        music_entry = labels['orbital_menu_mix']
        remote.breakpoint(music_entry)
        key(remote,32)
        started = game.step()
        assert started[0] == WAVE and started[24] == 1 and started[7] == 0
        if args.title_reset:
            assert remote.read(0x0071, 3) == basic_reset
            assert remote.read(0xfffe, 2) == ram_reset
        assert remote.read(0xff23, 1)[0] & 0x38 == idle_gate
        assert int.from_bytes(started[32:34],'big') == 2
        wave_start = remote.read(front(remote),6144)
        first_x = started[8] - ship_width//2
        first_y = started[9] - 8*repeat
        art = pack(mode, alternate_palette=alternate)
        assert started[21] == 4
        spider = art[4*4*16*(ship_width//4):]
        for y in range(16*repeat):
            for x in range(ship_width):
                expected = logical_pixel(spider,y//repeat*(ship_width//4),x,mode)
                actual = logical_pixel(wave_start,(first_y+y)*32,first_x+x,mode)
                assert expected == actual, (x,y,expected,actual)
        held = game.step()
        assert held[0] == WAVE and held[7] == 0
        key(remote,32,0)
        notes = set()
        for n in range(2,19):
            frame = game.step()
            if frame[30] & 8: notes.add(frame[25])
            assert frame[24] == (2 if n == 18 else 1), (n, frame.hex())
        assert (frame[8],frame[9]) != (started[8],started[9]), frame.hex()
        queued = remote.read(front(remote),6144)
        assert any(logical_pixel(queued,y*32,x,mode)
                   for y in range(first_y,first_y+16*repeat)
                   for x in range(first_x,first_x+ship_width))
        x = remote.read(0x4c03,1)[0]
        key(remote,122)
        frame = game.step()
        assert frame[3] == x-ship_step and frame[7]==2 and frame[24]==2,frame.hex()
        assert frame[29] == 0 and frame[30] in (0, 8),frame.hex()
        left_cannon = 3*ship_width//16
        right_cannon = 12*ship_width//16
        assert (frame[44], frame[43]) == (frame[3]+left_cannon, frame[3]+right_cannon),frame.hex()
        ship_pose=frame[23]
        assert ship_pose < 2,frame.hex()
        stride = ship_width//4
        offset = (36 + ship_pose) * 16 * stride
        ship = art[offset:offset+16*stride]
        video=remote.read(front(remote),6144)
        for shot_x in (frame[44], frame[43]):
            assert all(logical_pixel(video, y*32, shot_x, mode)
                       for y in range(ship_y-4, ship_y)), (shot_x, frame.hex())
        for y in range(16*repeat):
            for x in range(ship_width):
                origin=frame[3]&~1 if sg else frame[3]
                screen_x=origin+x
                value=logical_pixel(video,(ship_y+y)*32,screen_x,mode)
                expected=logical_pixel(ship,y//repeat*stride,x,mode)
                assert value==expected,(frame[3],x,y,value,expected)
                if value:
                    if sg:
                        assert video[(ship_y+y)*32+screen_x//4]&0xf0 == 0xd0
                    elif not alternate:
                        assert value == 2
        key(remote,120)
        before_opposed = ticks(remote)
        opposed = game.step()
        assert opposed[3] == frame[3] and not(opposed[29]&1)
        assert opposed[7] == 2 or opposed[4] == 1, opposed.hex()
        frame = opposed
        intervals = [delta_cycles(before_opposed,ticks(remote))] if frame[4] else []
        previous = ticks(remote)
        for _ in range(24):
            if frame[4]: break
            frame = game.track(frame)
            now = ticks(remote)
            intervals.append(delta_cycles(previous,now))
            previous = now
            if frame[30]&8: notes.add(frame[25])
            if frame[4]: break
        for _ in range(300):
            if frame[4]: break
            frame = game.track(frame)
            if frame[30]&8: notes.add(frame[25])
        assert frame[4]==1 and frame[1]==100 and frame[30]&2 and frame[34]==0,frame.hex()
        assert frame[35] == 0
        monitor(remote,'input reset')
        key(remote,120)
        ship_x = frame[3]
        now = ticks(remote)
        frame = game.step()
        assert frame[3] == ship_x+ship_step and frame[34] == 0
        blast_frame = delta_cycles(now,ticks(remote))
        print('cycles for frame after blast:',blast_frame,flush=True)
        assert blast_frame < 90000, ('blast stalled the next frame',blast_frame)
        key(remote,120,0)
        monitor(remote,'input reset')
        # XRoar's physical CoCo arrows use the same byte values as BASIC.
        assert game.pulse(8)[3] == frame[3]-ship_step
        assert game.pulse(9)[3] == frame[3]
        assert game.pulse(120)[3] == frame[3]+ship_step
        active = front(remote)
        before = remote.read(active,6144)
        assert remote.command(f'Z2,{active:x},1800') == 'OK'
        try:
            game.step()
        finally:
            remote.command(f'z2,{active:x},1800')
        assert remote.read(active,6144) == before and front(remote) != active
        old_front = front(remote)
        game.remote.until(labels['orbital_drawing'])
        prepared = remote.read(0x4c00,MARKER_SIZE)
        present = labels['<coco_video::hdb::DoubleBuffer>::present']
        remote.until(present)
        assert remote.command('Z3,ff03,1') == 'OK'
        assert remote.command('c') == 'S05'
        assert remote.command('c') == 'S05'
        poll = remote.registers()['pc']-2
        original = remote.read(poll,2)
        assert original in (b'\xe6\x84',b'\xa6\x84'),original.hex()
        uses_b = original[0] == 0xe6
        remote.write(poll,b'\xc6\0' if uses_b else b'\x86\0')
        remote.set_register('b' if uses_b else 'a',0)
        remote.command('z3,ff03,1')
        remote.until(present)
        remote.write(poll,original)
        assert front(remote) == old_front
        assert stable_frame(remote.read(0x4c00,MARKER_SIZE)) == stable_frame(prepared)
        frame = game.presented()
        assert front(remote) != old_front and stable_frame(frame) == stable_frame(prepared)
        # Set a repeatable starting energy for recharge. The
        # first kill above independently checks that it costs no energy.
        remote.write(int.from_bytes(frame[18:20], 'big'), b'\x5a')
        key(remote, 120)
        escaped = False
        escape_phases = set()
        for _ in range(300):
            frame = game.step()
            if frame[30]&8: notes.add(frame[25])
            if frame[30]&4: escaped = True
            if frame[34]==1: escape_phases.add(frame[35])
            if frame[0] == REFILL: break
        assert frame[0] == REFILL and frame[4] in (1, 2) and notes, (frame.hex(), notes)
        if escaped:
            assert escape_phases == {0,1,2,3}, escape_phases
        key(remote, 120, 0)
        energy = frame[1]
        assert energy == 90 - 10 * (2 - frame[4]), frame.hex()
        recovery = 4 * frame[4]
        key(remote,122)
        refill = game.step()
        key(remote,122,0)
        assert refill[1] == energy+1 and refill[3] == frame[3]-ship_step
        assert refill[30]&8 and refill[25] == 0
        refill_pitches = [refill[25]]
        for gain in range(2,5):
            refill = game.step()
            assert refill[1] == energy+gain
            assert refill[30]&8
            refill_pitches.append(refill[25])
        assert refill_pitches == [gain*8//recovery for gain in range(4)], refill_pitches
        refill_image = remote.read(front(remote),6144)
        assert any(logical_pixel(refill_image, y*32, x, mode)
                   for y in range(182,192) for x in range(34,94))
        assert not any(logical_pixel(refill_image, y*32, 0, mode) for y in range(182,192))
        if sg:
            assert refill_image[BAR_ROW*32+(14+energy+2)//4] & 0xf0 == 0x90
        else:
            assert logical_pixel(refill_image,BAR_ROW*32,14+energy+1,mode) == (3 if mode == 'pmode4' else 2 if alternate else 1)
        if mode == 'pmode4':
            for packed in (title, wave_start, queued, video, refill_image):
                assert not any(packed[:4*32])
                if packed is title:
                    assert not any(packed[188*32:192*32])
                else:
                    assert any(packed[182*32:192*32])
                assert not any(packed[::32]) and not any(packed[31::32])
            assert any(logical_pixel(queued, y*32, x, mode) == 1
                       for y in range(ship_y) for x in range(128))
            assert any(logical_pixel(video, y*32, x, mode) == 2
                       for y in range(ship_y) for x in range(128))
            progress.append('PMODE 4 alternate CSS, black picture margin and artifact colors')
        (args.output/'refill.pmode3').write_bytes(refill_image)
        progress += ['mode-appropriate title and start prompt','Space starts the wave','staggered route entries and native ship raster','silent autofire from both side cannons',
                     'held movement and autofire','opposite controls cancel','packed ship raster','visible-page guard',
                     'VSYNC timeout retries the same state','enemy movement and DAC effects',
                     'destroying scores without damage','animated refill with rising DAC tones','four-phase ship explosion']
        if escaped:
            progress.append('escaping costs energy and draws four departure phases')
        print('first wave and energy refill verified',flush=True)
        if manifest['lap_cycle'] == 10:
            remote.write(int.from_bytes(refill[39:41], 'big'), b'\x11')
            remote.write(int.from_bytes(refill[48:50], 'big'), b'\x00\x09')
        frame = game.wait(WAVE)
        if manifest['lap_cycle'] == 10:
            assert frame[46:48] == b'\x00\x01', frame.hex()
            assert int.from_bytes(frame[27:29],'big') == 164
            medal = remote.read(front(remote),6144)
            assert any(logical_pixel(medal,HUD_ROW*32,x,mode) for x in range(104,109))
        else:
            assert int.from_bytes(frame[27:29],'big') == 3
        assert frame[24] == 1
        # Drain the last few energy points with the shield. The first
        # wave's score still qualifies while the ship explosion plays.
        remote.write(int.from_bytes(frame[18:20],'big'),b'\x04')
        key(remote, ord('c'))
        death = []
        for _ in range(400):
            frame = game.step()
            if frame[0] == DYING:
                death.append(remote.read(front(remote), 6144)[ship_y*32:HUD_ROW*32])
            if frame[0] == INITIALS:
                break
        remote.breakpoint(music_entry, False)
        progress.append('title soundtrack stops when gameplay begins')
        monitor(remote,'input reset')
        assert frame[0] == INITIALS and frame[1] == 0,frame.hex()
        assert len(death) == 16 and len(set(death)) == 4
        score = int.from_bytes(frame[12:16],'big')
        initials_picture = remote.read(front(remote),6144)
        prompt = [x for x in range(128) if any(
            logical_pixel(initials_picture,y*32,x,mode) for y in range(149,159)
        )]
        assert abs(prompt[0]+prompt[-1]-127)<=2, prompt
        initial_cycles = []
        for length,value in enumerate(b'aBc',1):
            key(remote,value)
            start = ticks(remote)
            typed = game.step()
            initial_cycles.append(delta_cycles(start,ticks(remote)))
            assert typed[10] == length and typed[36:36+length] == b'ABC'[:length],typed.hex()
            letter_picture = remote.read(front(remote),6144)
            assert letter_picture[134*32:144*32] != initials_picture[134*32:144*32]
            assert initial_cycles[-1] < 75000, initial_cycles
            initials_picture = letter_picture
            key(remote,value,0)
            game.step()
        assert remote.read(0x4c0a,1) == b'\x03'
        assert remote.read(STACK_GUARD,len(canary)) == canary, 'game stack crossed its reserved boundary'
        key(remote,13)
        remote.until(labels['orbital_saving'])
        assert front(remote) == 0x0e00
        waiting = remote.read(0x0e00,6144)
        # Watch the whole saving screen, all SAM video selectors and the
        # PIA graphics selector through the ROM overlay and banked reload.
        watches = ('e00,1800','ffc0,14','ff22,1')
        for watch in watches:
            assert remote.command(f'Z2,{watch}') == 'OK'
        try:
            remote.until(symbols(args.build/'scores/program.map')['coco_main'])
            key(remote,13,0)
            remote.until(labels['_start'])
        finally:
            for watch in watches:
                remote.command(f'z2,{watch}')
        assert front(remote) == 0x0e00 and remote.read(0x0e00,6144) == waiting
        progress.append('saving screen survives BASIC overlay and reload')
        frame = game.presented()
        assert frame[0] == OVER and frame[11] == int(args.write_protected),frame.hex()
        assert int.from_bytes(frame[12:16],'big') == score
        assert remote.read(0x4c8e,7) == b'ABC'+score.to_bytes(4,'big')
        over = remote.read(front(remote),6144)
        if mode == 'pmode4':
            for start, pair in [(23,1), *((y,2) for y in (40,62,77,86,95,104,113))]:
                pixels = {logical_pixel(over, y*32, x, mode) for y in range(start,start+7) for x in range(128)}
                assert pixels == {0,pair}, (start,pixels)
        (args.output/'over.pmode3').write_bytes(over)
        print('Game Over and save status verified',flush=True)
        over_music = verify_menu_music(game, OVER, triangle, violin, square)
        arrangement = 'violin wavetable' if violin else 'square waves' if square else 'triangle voices' if triangle else 'drumline PCM'
        progress.append(f'Mars {arrangement} on title and Game Over')
        key(remote,113)
        assert remote.command('Z2,4c40,1') == 'OK'
        remote.command('c')
        assert remote.read(0x4c40,1) == b'B'

    def reopen(disk_path, log):
        with CoCo(disk_path,args.output/log,'decb',pseudo_regs=True) as machine:
            remote = machine.remote
            remote.sock.settimeout(20)
            release(remote)
            remote.until(labels['_start'])
            game = Session(remote,labels,ship_width)
            frame = game.presented()
            assert frame[0] == TITLE
            if args.title_reset:
                reset_title(game)
            assert remote.read(0x4c8e,7) == b'ABC'+score.to_bytes(4,'big')

    if args.write_protected:
        assert disk.read_bytes() == protected_header+image
        progress += ['initials entry','protected disk keeps the score in RAM']
    else:
        data = disk.read_bytes()
        entry = read_files(data)['SCORES.DAT']
        saved = entry['data']
        assert saved[6:13] == b'ABC'+score.to_bytes(4,'big'),saved[:16].hex()
        reopen(disk,'reopened.log')
        address = granule_offset(entry['granules'][0])
        fallback = bytearray(data)
        fallback[address+256:address+512] = saved[:256]
        fallback[address+8] ^= 1
        damaged = args.output/'corrupt-record.dsk'
        damaged.write_bytes(fallback)
        reopen(damaged,'corrupt-record.log')
        progress += ['initials entry','disk write-back','new session restores score',
                     'invalid record falls back to the other copy']
    mean = statistics.mean(intervals)
    report = dict(status='PASS',mode=mode,checks=progress,points_saved=score,initials_cycles=initial_cycles,
                  blast_frame_cycles=blast_frame, title_music_frame_cycles=title_music,
                  over_music_frame_cycles=over_music,
                  gameplay_frame_cycles=intervals,mean_frame_cycles=mean,
                  gameplay_fps=894886/mean)
    (args.output/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)


if __name__ == '__main__':
    main()
