"""Build the patrol's full-size sprites for each display mode."""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'examples/sprites/generated'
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


def pack(mode):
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
    a = p.parse_args()
    a.output.write_bytes(pack(a.mode))
