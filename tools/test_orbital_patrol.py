#!/usr/bin/env python3
"""Check Orbital Patrol through its PMODE 3 disk and the XRoar debugger."""
import argparse
import json
import os
from pathlib import Path
import statistics

from bench_measure import delta_cycles, monitor, ticks
from coco import CoCo
from ebdt_disk import granule_offset, read_files
from smoke import symbols
from std_disk_gate import prepare, release

ROOT = Path(__file__).resolve().parents[1]
TITLE, WAVE, REFILL, INITIALS, OVER = range(5)


def key(remote, value, on=1):
    result = monitor(remote, f'input key {value} {on}')
    assert not result, result


def front(remote):
    return ((remote.registers()['sam'] >> 3) & 127)*512


class Session:
    def __init__(self, remote, labels):
        self.remote = remote
        self.labels = labels

    def presented(self):
        self.remote.until(self.labels['orbital_presented'])
        return self.remote.read(0x4c00,23)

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
            delta = frame[8]-(frame[3]+8)
            if delta <= -2:
                key(remote,122)
            if delta >= 2:
                key(remote,120)
        key(remote,32)
        return self.step()


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--build',type=Path,default=ROOT/'build/orbital-patrol')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--write-protected',action='store_true')
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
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
        game = Session(remote,labels)
        frame = game.presented()
        assert frame[0] == TITLE
        (args.output/'title.pmode3').write_bytes(remote.read(front(remote),6144))
        print('title displayed',flush=True)
        assert game.pulse(13)[0] == WAVE
        x = remote.read(0x4c03,1)[0]
        # Uppercase Z injects Shift as well. Z/Space/Shift can make
        # a phantom Break on the CoCo keyboard matrix.
        key(remote,90)
        key(remote,32)
        frame = game.step()
        assert frame[3] == x-2 and frame[7],frame.hex()
        ship_pose=(frame[20]>>3)&3
        ship=(ROOT/f'examples/sprites/generated/invaders/defender-{ship_pose+1}.pmode3').read_bytes()
        video=remote.read(front(remote),6144)
        for y in range(32):
            for x in range(16):
                screen_x=frame[3]+x
                value=video[(160+y)*32+screen_x//4]>>(6-2*(screen_x&3))&3
                expected=ship[y//2*4+x//4]>>(6-2*(x&3))&3
                assert value==expected,(frame[3],x,y,value,expected)
        key(remote,120)
        opposed = game.step()
        assert opposed[3] == frame[3]
        monitor(remote,'input reset')
        # XRoar's physical CoCo arrows use the same byte values as BASIC.
        assert game.pulse(8)[3] == frame[3]-2
        assert game.pulse(9)[3] == frame[3]
        assert game.pulse(120)[3] == frame[3]+2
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
        prepared = remote.read(0x4c00,23)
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
        assert front(remote) == old_front and remote.read(0x4c00,23) == prepared
        frame = game.presented()
        assert front(remote) != old_front and frame == prepared
        intervals = []
        previous = ticks(remote)
        for _ in range(24):
            frame = game.track(frame)
            now = ticks(remote)
            intervals.append(delta_cycles(previous,now))
            previous = now
        for _ in range(300):
            frame = game.track(frame)
            if frame[0] == REFILL:
                break
        assert frame[0] == REFILL and frame[4]>0,frame.hex()
        energy = frame[1]
        monitor(remote,'input reset')
        refill = game.step()
        assert refill[1] > energy
        bar_byte = remote.read(front(remote)+150*32+4,1)[0]
        assert bar_byte == 0x55,hex(bar_byte)
        (args.output/'refill.pmode3').write_bytes(remote.read(front(remote),6144))
        progress += ['movement and simultaneous fire','opposite controls cancel','packed ship raster','visible-page guard',
                     'VSYNC timeout retries the same state','yellow expanding refill']
        print('first wave and yellow refill verified',flush=True)
        frame = game.wait(WAVE)
        # Put the player on its last five energy points. A real shot and
        # sprite collision must still cause defeat and qualify the score.
        remote.write(int.from_bytes(frame[18:20],'big'),b'\x05')
        for _ in range(400):
            frame = game.track(frame)
            if frame[0] == INITIALS:
                break
        monitor(remote,'input reset')
        assert frame[0] == INITIALS and frame[1] == 0,frame.hex()
        score = int.from_bytes(frame[12:16],'big')
        for value in b'ABC':
            game.pulse(value)
        assert remote.read(0x4c0a,1) == b'\x03'
        key(remote,13)
        # Overlay saves, reloads the game, and returns to Game Over.
        remote.until(symbols(args.build/'scores/program.map')['coco_main'])
        key(remote,13,0)
        frame = game.presented()
        assert frame[0] == OVER and frame[11] == int(args.write_protected),frame.hex()
        assert int.from_bytes(frame[12:16],'big') == score
        assert remote.read(0x4c8e,7) == b'ABC'+score.to_bytes(4,'big')
        (args.output/'over.pmode3').write_bytes(remote.read(front(remote),6144))
        print('Game Over and save status verified',flush=True)
        key(remote,113)
        assert remote.command('Z2,4c40,1') == 'OK'
        remote.command('c')
        assert remote.read(0x4c40,1) == b'B'

    def reopen(disk_path, log):
        with CoCo(disk_path,args.output/log,'decb',pseudo_regs=True) as machine:
            remote = machine.remote
            remote.sock.settimeout(20)
            release(remote)
            frame = Session(remote,labels).presented()
            assert frame[0] == TITLE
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
    report = dict(status='PASS',checks=progress,points_saved=score,
                  gameplay_frame_cycles=intervals,mean_frame_cycles=mean,
                  gameplay_fps=894886/mean)
    (args.output/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)


if __name__ == '__main__':
    main()
