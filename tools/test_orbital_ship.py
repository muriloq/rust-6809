#!/usr/bin/env python3
"""Replay every banking pose and compare the live ship to its packed art."""
import argparse
import json
import os
from pathlib import Path

from coco import CoCo
from orbital_artifact import disk_path
from pack_orbital_ship import SHIP_ADDRESS, SHIP_LIMIT, SHIP_SIZE, ship_frames, ship_resource
from smoke import symbols
from std_disk_gate import prepare, release
from test_orbital_patrol import ROOT, Session, WAVE, front, game_start, key, swap_artifact_phase


def verify(build, output):
    manifest = json.loads((build / 'manifest.json').read_text())
    mode = manifest['mode']
    alternate = manifest.get('pmode3_alternate_palette', False)
    repeat = manifest["sprite_row_repeat"]
    ship_step = manifest.get("ship_step", 1)
    ship_y = 162 - SHIP_SIZE * repeat
    frames = list(ship_frames(mode, alternate_palette=alternate))
    resource = ship_resource(mode, alternate_palette=alternate)
    labels = symbols(build / 'game/program.map')
    output.mkdir(parents=True, exist_ok=False)
    disk = output / 'test.dsk'
    disk.write_bytes(prepare(disk_path(build).read_bytes()))
    os.environ.setdefault('XROAR', str(ROOT / '.tools/xroar-input/bin/xroar'))
    with CoCo(disk, output / 'xroar.log', 'decb', pseudo_regs=True) as machine:
        remote = machine.remote
        remote.sock.settimeout(15)
        release(remote)
        game_start(remote, labels)
        assert remote.read(SHIP_ADDRESS, len(resource)) == resource
        game = Session(remote, labels, SHIP_SIZE)
        game.presented()
        if mode == 'pmode4':
            # A warm reset must swap the new art as well as the enemy art.
            remote.until(labels['orbital_menu_sample'])
            remote.set_register('pc', labels['orbital_title_reset_ram'])
            remote.until(labels['orbital_title_reset'])
            game.presented()
            assert remote.read(SHIP_ADDRESS, 1) == b'\1'
            frames = [swap_artifact_phase(frame) for frame in frames]
        guard = bytes(range(0xa0, 0xb0))
        remote.write(SHIP_LIMIT, guard)
        game.step()
        key(remote, 32)
        first = game.wait(WAVE)
        key(remote, 32, 0)

        def check(frame, pose):
            assert frame[23] == pose, (pose, frame.hex())
            x = frame[3]
            actual = remote.read(front(remote) + ship_y * 32, SHIP_SIZE * repeat * 32)
            for y in range(SHIP_SIZE * repeat):
                for i in range(SHIP_SIZE):
                    offset = (y // repeat) * (SHIP_SIZE // 4) + i // 4
                    expected = (frames[pose][offset] >> (6 - 2*(i & 3))) & 3
                    value = (actual[y*32+(x+i)//4] >> (6 - 2*((x+i) & 3))) & 3
                    assert value == expected, (pose, x, y, i, value, expected)
            assert remote.read(SHIP_LIMIT, len(guard)) == guard

        check(first, 5)
        x = first[3]
        for letter, direction, outward, inward in (
            ('a', -1, range(4, -1, -1), range(1, 6)),
            ('d', 1, range(6, 11), range(9, 4, -1)),
        ):
            key(remote, ord(letter))
            for pose in outward:
                x += direction * ship_step
                frame = game.step()
                assert frame[3] == x, (letter, frame[3], x)
                check(frame, pose)
            key(remote, ord(letter), 0)
            for pose in inward:
                frame = game.step()
                assert frame[3] == x
                check(frame, pose)
    print(f'{mode}: all 11 ship poses and both returns to neutral verified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--build', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    verify(args.build, args.output)
