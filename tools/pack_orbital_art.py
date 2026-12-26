"""Build the patrol's full-size sprites for each display mode."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'examples/sprites/generated'
PMODE3_ALTERNATE_SPRITES = ROOT / 'examples/orbital-patrol/assets/pmode3-alternate-sprites.json'
PMODE3_ALTERNATE_INK = {'.': 0, 'c': 1, 'm': 2, 'o': 3}
PMODE3_ENEMIES = ROOT / 'examples/orbital-patrol/assets/pmode3-enemies.json'
PMODE3_INK = {'.': 2, 'g': 0, 'y': 1, 'b': 2, 'r': 3}
PMODE4_ENEMIES = ROOT / 'examples/orbital-patrol/assets/pmode4-enemies.json'
PMODE4_INK = {'.': 0, 'o': 1, 'b': 2, '#': 3}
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


def monochrome_bytes(data, mode):
    """Keep every occupied pixel; use one native foreground and background."""
    if mode.startswith('sg24'):
        return bytes(0xc0 | (byte & 15) if byte & 15 else 0x80 for byte in data)
    ink = 3 if mode == 'pmode4' else 2
    return bytes(sum(ink << shift for shift in (6,4,2,0) if (byte >> shift) & 3)
                 for byte in data)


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


def pack(mode, *, original_colors=False, alternate_palette=False):
    source_mode = 'sg24' if mode.startswith('sg24') else 'pmode3'
    drawings = {}
    if not original_colors:
        if mode == 'pmode3':
            if alternate_palette:
                drawings = drawn_frames(PMODE3_ALTERNATE_SPRITES, PMODE3_ALTERNATE_INK, include_ship=True)
            else:
                drawings = drawn_frames(PMODE3_ENEMIES, PMODE3_INK)
        elif mode == 'pmode4':
            drawings = drawn_frames(PMODE4_ENEMIES, PMODE4_INK)
    art = bytearray()
    for actor, pose, size in frames():
        if (actor, pose) in drawings:
            art.extend(drawings[actor, pose])
            continue
        data = (ASSETS / f'{actor}-{pose}.{source_mode}').read_bytes()
        if mode == 'pmode3' and not original_colors:
            # The defender's original panels become green, yellow and red.
            colors = (2, 1, 0, 3)
            art.extend(sum(colors[(byte >> shift) & 3] << shift for shift in (6, 4, 2, 0))
                       for byte in data)
            continue
        if actor == ACTORS[-1]:
            data = data.translate(CYAN_BYTE if source_mode == 'sg24' else BLUE_BYTE)
        elif mode == 'pmode4':
            data = data.translate(ARTIFACT_BYTE)
        art.extend(data if original_colors else monochrome_bytes(data, mode))
    assert len(art) == (4864 if source_mode == 'sg24' else 2432)
    return bytes(art)


if __name__ == '__main__':
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('mode', choices=MODES)
    p.add_argument('output', type=Path)
    p.add_argument('--original-colors', action='store_true', help='export the preserved original color art')
    p.add_argument('--alternate-palette', action='store_true', help='use the alternate PMODE 3 palette')
    p.add_argument('--enemies-only', action='store_true', help='omit the legacy defender frames')
    a = p.parse_args()
    if a.alternate_palette and (a.mode != 'pmode3' or a.original_colors):
        p.error('--alternate-palette requires the PMODE 3 game artwork')
    data = pack(a.mode, original_colors=a.original_colors, alternate_palette=a.alternate_palette)
    a.output.write_bytes(data[:-128] if a.enemies_only and not a.mode.startswith('sg24') else data)
