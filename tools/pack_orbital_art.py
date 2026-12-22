"""Build the patrol's full-size sprites for each display mode."""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'examples/sprites/generated'
ACTORS = ('invaders/crab', 'invaders/beetle', 'invaders/scorpion', 'invaders/mantis',
          'spider', 'wasp', 'dragon', 'invaders/defender')
MODES = ('pmode3', 'pmode4', 'sg24', 'sg24-native')


# PMODE 3 source ink to PMODE 4 artifact pair: transparent, white, blue, orange.
ARTIFACT_BYTE = bytes(sum((0, 3, 2, 1)[(value >> shift) & 3] << shift
                          for shift in (6, 4, 2, 0)) for value in range(256))


def correct_sg_aspect(data, width):
    """Halve horizontal samples only, preserving source rows and occupied pairs."""
    stride = width // 2
    for offset in range(0, len(data), stride):
        row = data[offset:offset + stride]
        for left, right in zip(row[::2], row[1::2], strict=True):
            left_bits, right_bits = left & 15, right & 15
            color = left if left_bits.bit_count() > right_bits.bit_count() else right
            yield 0x80 | (color & 0x70) | (10 if left_bits else 0) | (5 if right_bits else 0)


def pack(mode):
    source_mode = 'sg24' if mode.startswith('sg24') else 'pmode3'
    art = bytearray()
    for actor in ACTORS:
        poses = (1, 2, 3, 2) if actor == 'dragon' else (1, 2, 3, 4)
        size = 32 if actor == 'dragon' else 16
        for pose in poses:
            data = (ASSETS / f'{actor}-{pose}.{source_mode}').read_bytes()
            if mode == 'pmode4':
                data = data.translate(ARTIFACT_BYTE)
            elif mode == 'sg24':
                data = correct_sg_aspect(data, size)
            art.extend(data)
    assert len(art) == (5632 if mode == 'sg24-native' else 2816)
    return bytes(art)


if __name__ == '__main__':
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('mode', choices=MODES)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    a.output.write_bytes(pack(a.mode))
