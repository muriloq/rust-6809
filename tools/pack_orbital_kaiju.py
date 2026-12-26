"""Pack the three original Kaiju poses for the doubled bitmap blitter."""
import json

from pack_orbital_art import ROOT

POSES = ROOT / 'examples/orbital-patrol/assets/kaiju-poses.json'
KAIJU_ADDRESS = 0x4540
SIZE = 24
COLORS = {
    'pmode3': {'.': 2, 'r': 3, 'g': 0, 'y': 1},
    'pmode3-alternate': {'.': 0, 'r': 3, 'g': 1, 'y': 2},
    'pmode4': {'.': 0, 'r': 1, 'g': 2, 'y': 3},
}


def kaiju_resource(mode, *, alternate_palette=False):
    palette = COLORS['pmode3-alternate' if alternate_palette else mode]
    poses = json.loads(POSES.read_text())
    if len(poses) != 3:
        raise ValueError('Expected three Kaiju poses')
    data = bytearray()
    for pose in poses:
        if len(pose) != SIZE or any(len(row) != SIZE or set(row) - palette.keys() for row in pose):
            raise ValueError('Expected a 24×24 Kaiju grid using ., r, g and y')
        data.extend(sum(palette[ink] << (6-2*i) for i, ink in enumerate(row[x:x+4]))
                    for row in pose for x in range(0, SIZE, 4))
    return bytes(data)
