"""Scale the ship artwork and pack it as trimmed native scanlines."""
import argparse
import json
from pathlib import Path

from pack_orbital_art import ROOT

POSES = ROOT / 'examples/orbital-patrol/assets/ship-poses.json'
# Below the private game stack, above Disk BASIC's lowered memory limit.
SHIP_ADDRESS = 0x4100
FONT_ADDRESS = 0x4348
SHIP_LIMIT = 0x4720
SOURCE_SIZE = 32
SHIP_SIZE = 16
SHIP_FRAMES = 11
INKS = {
    'pmode3': {'.': 2, 'r': 1, 's': 3, 'c': 2},
    'pmode3-alternate': {'.': 0, 'r': 3, 's': 1, 'c': 2},
    'pmode4': {'.': 0, 'r': 3, 's': 1, 'c': 2},
}


def scale_pose(pose):
    for y in range(0, SOURCE_SIZE, 2):
        row = []
        for x in range(0, SOURCE_SIZE, 2):
            block = pose[y][x:x+2] + pose[y+1][x:x+2]
            if block.count('.') > 2:
                row.append('.')
            elif 'c' in block:
                # The canopy is narrow enough to disappear under majority sampling.
                row.append('c')
            else:
                row.append(max('rs', key=block.count))
        yield ''.join(row)


def primary_pose(rows):
    """Paint the central fuselage and frame the canopy against the blue sky."""
    for y, row in enumerate(rows):
        rim = list(row)
        for x, part in enumerate(row):
            if part == 's' and 2 <= y <= 13 and 7 <= x <= 8:
                rim[x] = 'r'
            elif part == 'c':
                for side in (x-1, x+1):
                    if 0 <= side < len(row) and row[side] == '.':
                        rim[side] = 'r'
        yield rim


def ship_frames(mode, *, alternate_palette=False):
    ink = INKS['pmode3-alternate' if alternate_palette else mode]
    poses = json.loads(POSES.read_text())
    if len(poses) != SHIP_FRAMES:
        raise ValueError('Expected 11 ship poses')
    for pose in poses:
        if len(pose) != SOURCE_SIZE or any(len(row) != SOURCE_SIZE or set(row) - ink.keys() for row in pose):
            raise ValueError('Expected a 32×32 ship grid using ., r, s and c')
        rows = scale_pose(pose)
        if mode == 'pmode3' and not alternate_palette:
            rows = primary_pose(rows)
        yield bytes(sum(ink[cell] << (6 - 2*i) for i, cell in enumerate(row[x:x+4]))
                    for row in rows for x in range(0, SHIP_SIZE, 4))


def ship_resource(mode, *, alternate_palette=False):
    background = INKS['pmode3-alternate' if alternate_palette else mode]['.'] * 0x55
    offsets = bytearray([0])  # Artifact phase applied to this resource.
    stream = bytearray()
    origin = SHIP_ADDRESS + 1 + SHIP_FRAMES * 2
    for frame in ship_frames(mode, alternate_palette=alternate_palette):
        offsets.extend((origin + len(stream)).to_bytes(2, 'big'))
        stride = SHIP_SIZE // 4
        for n in range(0, len(frame), stride):
            row = frame[n:n+stride]
            data = row.strip(bytes([background]))
            if data:
                left = len(row) - len(row.lstrip(bytes([background])))
                stream.append(left * 16 + len(data))
                stream.extend(data)
            else:
                stream.append(0)
    result = offsets + stream
    if SHIP_ADDRESS + len(result) > FONT_ADDRESS:
        raise ValueError(f'Ship resource overlaps the glyph tables ({len(result)} bytes)')
    return bytes(result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('mode', choices=('pmode3', 'pmode4'))
    parser.add_argument('output', type=Path)
    parser.add_argument('--alternate-palette', action='store_true')
    args = parser.parse_args()
    args.output.write_bytes(ship_resource(args.mode, alternate_palette=args.alternate_palette))
