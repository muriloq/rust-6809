#!/usr/bin/env python3
"""Exercise the warning, a full Kaiju fight and the pending wave in XRoar."""
import argparse
import json
import os
from pathlib import Path

from bench_measure import delta_cycles, ticks
from coco import CoCo
from orbital_artifact import disk_path
from pack_orbital_kaiju import kaiju_resource
from pack_orbital_ship import SHIP_LIMIT
from smoke import symbols
from std_disk_gate import prepare, release
from test_orbital_patrol import HUD_ROW, ROOT, REFILL, WAVE, Session, framebuffer_palette, front, game_start, key, logical_pixel
from test_orbital_shield import shot_layout

WARNING, BOSS, BLAST, VICTORY = 6, 7, 8, 9
CPU_HZ = 894886


def verify(build, output):
    manifest = json.loads((build/'manifest.json').read_text())
    mode = manifest['mode']
    assert manifest['kaiju'] and mode in ('pmode3', 'pmode4')
    pixels = framebuffer_palette(manifest)
    art = kaiju_resource(mode, alternate_palette=manifest.get('pmode3_alternate_palette', False))
    labels = symbols(build/'game/program.map')
    output.mkdir(parents=True, exist_ok=False)
    disk = output/'kaiju.dsk'
    disk.write_bytes(prepare(disk_path(build).read_bytes()))
    os.environ.setdefault('XROAR', str(ROOT/'.tools/xroar-input/bin/xroar'))
    with CoCo(disk, output/'xroar.log', pseudo_regs=True) as machine:
        remote = machine.remote
        release(remote)
        game_start(remote, labels)
        game = Session(remote, labels, 16)
        game.presented()
        guard = bytes(range(0xa0, 0xb0))
        remote.write(SHIP_LIMIT, guard)
        game.step()
        key(remote, 32)
        game.wait(WAVE)
        key(remote, 32, 0)
        refill = game.wait(REFILL)
        # The first route on lap two is global wave 19. Its refill hands
        # off to the boss before global wave 20 (the second route).
        remote.write(int.from_bytes(refill[48:50], 'big'), b'\0\2')
        warning = game.wait(WARNING)
        started = ticks(remote)
        assert warning[2] == 1 and warning[26] == 0
        warning_pixels = remote.read(front(remote), 6144)
        for y in (77, 94):
            assert any(logical_pixel(warning_pixels, row*32, x, pixels)
                       for row in range(y, y+7) for x in range(128))
        energy = int.from_bytes(warning[18:20], 'big')
        remote.write(energy, b'\x50')
        boss = game.wait(BOSS)
        elapsed = delta_cycles(started, ticks(remote))
        assert 2.9 < elapsed / CPU_HZ < 3.3, elapsed
        assert boss[1] == 80 and boss[21] == 8 and boss[26] == 20 and boss[45] != 255
        assert boss[47] == 0
        margin = 4 if mode == 'pmode4' else 0

        # Match the first live dragon against the exact 2× native palette pixels.
        pose = boss[22] & 3
        pose = 1 if pose == 3 else pose
        source = art[pose*144:(pose+1)*144]
        target = remote.read(front(remote), 96*32)
        for row in range(96):
            for x in range(48):
                expected = logical_pixel(source, (row//4)*6, x//2, pixels)
                actual = logical_pixel(target, row*32, margin+x, pixels)
                # Its center-bottom muzzle may occupy pixels of the dragon.
                if x != 24 or row not in (94, 95):
                    assert actual == expected, (x, row, expected, actual)

        score = int.from_bytes(boss[12:16], 'big')
        health = boss[26]
        positions = [boss[8]]
        key(remote, ord('s'))
        for _ in range(1800):
            boss = game.step()
            if boss[0] != BOSS:
                break
            assert boss[45] != 255, 'Kaiju left its shot slot empty'
            assert 0 < boss[26] <= health
            health = boss[26]
            positions.append(boss[8])
        key(remote, ord('s'), 0)
        assert boss[0] == BLAST and boss[2] == 1, boss.hex()
        assert boss[1] == 100 and int.from_bytes(boss[12:16], 'big') == score + 8000
        assert boss[45] == 255 and boss[30] & 64
        medals = manifest.get('kaiju_medals', False)
        if medals:
            assert boss[47] == 1
            hud = remote.read(front(remote) + HUD_ROW * 32, 5 * 32)
            for row, mask in enumerate((5, 6, 4, 6, 5)):
                assert [logical_pixel(hud, row*32, x, pixels) for x in range(105, 108)] == [
                    (mask >> bit) & 1 for bit in (2, 1, 0)
                ]
        deltas = [right-left for left,right in zip(positions, positions[1:])]
        assert set(deltas) == {-4, 4}
        assert min(positions) == margin + 24 and max(positions) == 104 - margin
        blast = remote.read(front(remote), 96*32)
        left = boss[8] - 24
        for top in (0, 32, 64):
            for x0 in (left, left+16, left+32):
                assert any(logical_pixel(blast, y*32, x, pixels)
                           for y in range(top, top+32) for x in range(x0, x0+16))
        blast_frames = 1
        while boss[0] == BLAST:
            boss = game.step()
            blast_frames += boss[0] == BLAST
        assert blast_frames == 8 and boss[0] == VICTORY
        message_started = ticks(remote)
        fanfare_frames = int(bool(boss[30] & 8))
        message = remote.read(front(remote), 6144)
        for top in (77, 94):
            assert any(logical_pixel(message, row*32, x, pixels)
                       for row in range(top, top+7) for x in range(128))
        for _ in range(149):
            boss = game.step()
            assert boss[0] == VICTORY
            fanfare_frames += bool(boss[30] & 8)
        boss = game.step()
        assert boss[0] == WAVE and boss[2] == 1, boss.hex()
        assert boss[1] == 100 and int.from_bytes(boss[12:16], 'big') == score + 8000
        held = delta_cycles(message_started, ticks(remote)) / CPU_HZ
        assert 4.9 <= held <= 5.4 and fanfare_frames == 32, (held, fanfare_frames)
        assert remote.read(SHIP_LIMIT, len(guard)) == guard
        if medals:
            assert boss[47] == 1
            (step_enemy_shot,) = [address for name, address in labels.items() if '4Game15step_enemy_shot' in name]
            remote.until(step_enemy_shot)
            registers = remote.registers()
            energy, _, aim_x, projectile = shot_layout(remote, registers['x'], boss, manifest)
            assert remote.read(projectile, 1) == b'\0'
            x = boss[3].to_bytes(2, 'big')
            remote.write(aim_x, x)
            remote.write(projectile, b'\1' + x + (HUD_ROW - 32 - 7).to_bytes(2, 'big'))
            remote.until(int.from_bytes(remote.read(registers['s'], 2), 'big'))
            assert remote.read(energy, 1) == b'\x59', 'one medal should reduce a shot to 11 damage'
            print(f'{mode}: after the fight, the K medal reduces a hit from 12 to 11')
        print(f'{mode}: 48×48 Kaiju, 20 HP, full-area explosion, fanfare and {held:.2f}s victory screen PASS')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    verify(args.build, args.output)
