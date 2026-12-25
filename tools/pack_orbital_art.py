"""Build the patrol's full-size sprites for each display mode."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'examples/sprites/generated'
PMODE3_ALTERNATE_SPRITES = ROOT / 'examples/orbital-patrol/assets/pmode3-alternate-sprites.json'
PMODE3_ALTERNATE_INK = {'.': 0, 'c': 1, 'm': 2, 'o': 3}
ACTORS = ('invaders/crab', 'invaders/beetle', 'invaders/scorpion', 'invaders/mantis',
          'spider', 'wasp', 'dragon', 'invaders/defender')
SG_MODES = ('sg24-orig', 'sg24-double', 'sg24-triple', 'sg24-square', 'sg24', 'sg24-native')
MODES = ('pmode3', 'pmode4', *SG_MODES)

ARTIFACT_BYTE = bytes(sum((0, 3, 2, 1)[(value >> shift) & 3] << shift
                          for shift in (6, 4, 2, 0)) for value in range(256))
BLUE_BYTE = bytes(sum(2 << shift for shift in (6, 4, 2, 0) if (value >> shift) & 3)
                  for value in range(256))
CYAN_BYTE = bytes(0xd0 | (value & 15) if value & 15 else 0x80 for value in range(256))


def frames():
    """Yield (actor, pose, logical size) in the game's packed order."""
    for actor in ACTORS:
        poses = (1, 2) if actor == ACTORS[-1] else (1, 2, 3) if actor == 'dragon' else (1, 2, 3, 4)
        for pose in poses:
            yield actor, pose, 32 if actor == 'dragon' else 16


def drawn_frames(asset, ink, *, include_ship=False):
    expected = {(actor, pose): size for actor, pose, size in frames()
                if include_ship or actor != ACTORS[-1]}
    drawings = json.loads(asset.read_text())
    rows_by_pose = {(actor, pose): rows for actor, poses in drawings.items()
                    for pose, rows in enumerate(poses, 1)}
    if rows_by_pose.keys() != expected.keys():
        raise ValueError(f'{asset.name} must contain exactly the required actors and poses')
    packed = {}
    for frame, size in expected.items():
        rows = rows_by_pose[frame]
        if len(rows) != size or any(len(row) != size or set(row) - ink.keys() for row in rows):
            raise ValueError(f'{asset.name} {frame}: expected a {size}×{size} grid using {tuple(ink)}')
        packed[frame] = bytes(
            sum(ink[value] << (6 - 2 * pixel) for pixel, value in enumerate(row[x:x + 4]))
            for row in rows for x in range(0, size, 4)
        )
    return packed


# Preserve each part as the primary palette changes to the alternate one.
ALTERNATE_BYTE = bytes(sum((1, 2, 0, 3)[(byte >> shift) & 3] << shift
                           for shift in (6, 4, 2, 0)) for byte in range(256))


def pack(mode, *, alternate_palette=False):
    if alternate_palette:
        if mode != 'pmode3':
            raise ValueError('the alternate palette requires PMODE 3')
        drawings = drawn_frames(PMODE3_ALTERNATE_SPRITES, PMODE3_ALTERNATE_INK, include_ship=True)
        return b''.join(drawings[actor, pose] for actor, pose, _ in frames())
    source_mode = 'sg24' if mode.startswith('sg24') else 'pmode3'
    art = bytearray()
    for actor, pose, size in frames():
        data = (ASSETS / f'{actor}-{pose}.{source_mode}').read_bytes()
        if actor == ACTORS[-1]:
            data = data.translate(CYAN_BYTE if source_mode == 'sg24' else BLUE_BYTE)
        elif mode == 'pmode4':
            data = data.translate(ARTIFACT_BYTE)
        art.extend(data)
    assert len(art) == (4864 if source_mode == 'sg24' else 2432)
    return bytes(art)


if __name__ == '__main__':
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('mode', choices=MODES)
    p.add_argument('output', type=Path)
    p.add_argument('--alternate-palette', action='store_true', help='use the alternate PMODE 3 palette')
    a = p.parse_args()
    if a.alternate_palette and a.mode != 'pmode3':
        p.error('--alternate-palette requires the PMODE 3 game artwork')
    a.output.write_bytes(pack(a.mode, alternate_palette=a.alternate_palette))
