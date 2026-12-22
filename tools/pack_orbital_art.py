"""Build the patrol's medium and compact sprites from one native asset mode."""
import argparse
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'examples/sprites/generated'
ACTORS = ('invaders/crab', 'invaders/beetle', 'invaders/scorpion', 'invaders/mantis',
          'spider', 'wasp', 'dragon', 'invaders/defender')
UNITS = {'pmode3': 4, 'pmode4': 8, 'sg24': 2}
MODES = (*UNITS, 'sg24-native')


def pixel(data, size, mode, x, y):
    unit = UNITS[mode]
    value = data[y * (size // unit) + x // unit]
    if mode == 'sg24':
        occupied = value & (10 if x % 2 == 0 else 5)
        return 8 | ((value >> 4) & 7) if occupied else 0
    bits = 8 // unit
    return (value >> (8 - bits * (x % unit + 1))) & ((1 << bits) - 1)


def resize(data, source, size, mode):
    width = size // 2 if mode == 'sg24' else size
    sx_scale, sy_scale = source // width, source // size
    for y in range(size):
        row = []
        for x in range(width):
            votes = Counter(pixel(data, source, mode, x * sx_scale + dx, y * sy_scale + dy)
                            for dx in range(sx_scale) for dy in range(sy_scale))
            votes.pop(0, None)
            row.append(max(votes.items(), key=lambda pair: (pair[1], -pair[0]), default=(0, 0)))
        if mode == 'sg24':
            for (left, lw), (right, rw) in zip(row[::2], row[1::2], strict=True):
                color = left if lw > rw else right
                yield 0x80 | ((color & 7) << 4) | (10 if left else 0) | (5 if right else 0)
        else:
            # PMODE 4 doubles each horizontal sample. Its pair of identical
            # one-bit pixels uses the same logical positions as PMODE 3.
            for x in range(0, width, 4):
                value = 0
                for color, _ in row[x:x+4]:
                    value = (value << 2) | (3 * color if mode == 'pmode4' else color)
                yield value


def pack(mode):
    if mode == 'sg24-native':
        return b''.join((ASSETS / f'{actor}-{pose}.sg24').read_bytes()
                        for actor in ACTORS
                        for pose in ((1, 2, 3, 2) if actor == 'dragon' else (1, 2, 3, 4)))
    art = bytearray()
    for size, actors in ((16, ACTORS), (8, ACTORS[:-1])):
        for actor in actors:
            poses = (1, 2, 3, 2) if actor == 'dragon' else (1, 2, 3, 4)
            for pose in poses:
                data = (ASSETS / f'{actor}-{pose}.{mode}').read_bytes()
                art.extend(resize(data, 32 if actor == 'dragon' else 16, size, mode))
    assert len(art) == 2496
    return bytes(art)


if __name__ == '__main__':
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('mode', choices=MODES)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    a.output.write_bytes(pack(a.mode))
