#!/usr/bin/env python3
"""Build native Earth rows and straight-line shield blitters for Orbital Patrol."""

import sys
from collections import defaultdict
from pathlib import Path

from pack_orbital_art import ALTERNATE_BYTE


def earth(sg, pm4, *, alternate_palette=False):
    # 128 logical columns. SG24 shares one color per group of four.
    result = bytearray()

    def inside(px, y):
        return (px - 64)**2 * 100 + (9-y)**2 * 900 <= 90_000

    for y in range(10):
        for x in range(0, 128, 4):
            colors = []
            for px in range(x, x + 4):
                if not inside(px, y):
                    colors.append(2 if alternate_palette else None)
                elif alternate_palette and (y == 0 or not all(inside(nx, ny) for nx, ny in (
                        (px - 1, y), (px + 1, y), (px, y - 1)))):
                    colors.append(0)
                elif y == 0 or (y < 4 and (px + 2*y) % 13 < 5):
                    colors.append(3 if pm4 else 1)
                elif abs(px - (49 + 2*y)) < 7 or abs(px - (77 - y)) < 5:
                    colors.append(1 if pm4 else 0)
                else:
                    colors.append(2)
            if sg:
                # Color the group using its first occupied pixel.
                color = next((ink for ink in colors if ink is not None), 0)
                left = 10 if any(ink is not None for ink in colors[:2]) else 0
                right = 5 if any(ink is not None for ink in colors[2:]) else 0
                result.append(0x80 | color << 4 | left | right)
            else:
                result.append(sum((ink or 0) << (6 - 2*i) for i, ink in enumerate(colors)))
    return result.translate(ALTERNATE_BYTE) if alternate_palette else result


def shield(sg, pm4, phase):
    width = 16  # Native pixels, including SG24's two logical columns per pixel.
    spans = [(5, 11), (3, 6), (2, 4), (1, 3), (0, 2), (0, 1), (0, 1), (0, 1)]
    lanes = 2 if sg else 4
    for y, (lo, hi) in enumerate(spans):
        pixels = set(range(lo, hi))
        pixels.update(width - 1 - x for x in tuple(pixels))
        groups = defaultdict(list)
        for x in sorted(pixels):
            column, lane = divmod(x + phase, lanes)
            groups[column].append(lane)
        for column, indexes in groups.items():
            if sg:
                clear = 0x0f
                ink = 0x90 | sum((10, 5)[lane] for lane in indexes)
            else:
                mask = sum(3 << (6 - 2*lane) for lane in indexes)
                clear = 255 ^ mask
                ink = mask if pm4 else sum(1 << (6 - 2*lane) for lane in indexes)
            offset = y * 32 + column
            yield f'        lda {offset},x\n        anda #{clear}\n        ora #{ink}\n        sta {offset},x\n'


def overlap(sg, repeat):
    yield """
.section .text.orbital_sprite_overlay,"ax",@progbits
.globl orbital_sprite_overlay
orbital_sprite_overlay:
        pshs y,u
        ldu ,x
        ldy 2,x
        ldd 4,x
        pshs a,b
"""
    yield """        leas -1,s
.Lsprite_row:
        lda 1,s
        sta ,s
.Lsprite_cell:
        lda ,y+
"""
    if sg:
        yield '        cmpa #$80\n'
    yield '        beq .Lsprite_next\n        pshs a\n'
    if not sg:
        yield """        tfr a,b
        lsrb
        orb ,s
        andb #$55
        pshs b
        lslb
        orb ,s
        comb
        stb ,s
"""
    for row in range(repeat):
        yield f'        lda {row*32},u\n'
        yield '        anda #15\n        ora ,s\n' if sg else '        anda ,s\n        ora 1,s\n'
        yield f'        sta {row*32},u\n'
    yield f'        leas {1 if sg else 2},s\n'
    yield f"""
.Lsprite_next:
        leau 1,u
        dec ,s
        bne .Lsprite_cell
        ldb 1,s
        negb
        leau {repeat*32},u
        leau b,u
        dec 2,s
        bne .Lsprite_row
        leas 3,s
        puls u,y,pc
"""


def main():
    mode, assembler, bitmap, repeat, *palette = sys.argv[1:]
    alternate = palette == ["--alternate-palette"]
    sg, pm4 = mode.startswith('sg24'), mode == 'pmode4'
    Path(bitmap).write_bytes(earth(sg, pm4, alternate_palette=alternate))
    with Path(assembler).open('a') as out:
        out.writelines(overlap(sg, int(repeat)))
        for phase in range(2 if sg else 4):
            name = f'orbital_shield_{phase}'
            out.write(f'\n.section .text.{name},"ax",@progbits\n.globl {name}\n{name}:\n')
            out.writelines(shield(sg, pm4, phase))
            out.write('        rts\n')


if __name__ == '__main__':
    main()
