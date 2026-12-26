#!/usr/bin/env python3
"""Build native Earth rows and straight-line shield blitters for Orbital Patrol."""

import sys
from itertools import groupby
from collections import defaultdict
from pathlib import Path

from pack_orbital_art import ALTERNATE_BYTE


def earth(sg, pm4, *, alternate_palette=False):
    # 128 logical columns. SG24 shares one color per group of four.
    result = bytearray()
    pm3 = not (sg or pm4)

    def inside(px, y):
        return (px - 64)**2 * 100 + (9-y)**2 * 900 <= 90_000

    for y in range(10):
        for x in range(0, 128, 4):
            colors = []
            for px in range(x, x + 4):
                if not inside(px, y):
                    colors.append(2 if pm3 else None)
                elif pm3 and (y == 0 or not all(inside(nx, ny) for nx, ny in (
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
    return result.translate(ALTERNATE_BYTE) if pm3 and alternate_palette else result


def packed_earth(data):
    """Encode solid runs and literal groups with a zero terminator."""
    runs = bytearray()
    literal = bytearray()
    for ink, group in groupby(data):
        count = sum(1 for _ in group)
        if count >= 3:
            if literal:
                runs.extend([len(literal), *literal])
                literal.clear()
            while count:
                length = min(127, count)
                runs.extend([0x80 | length, ink])
                count -= length
        else:
            for _ in range(count):
                if len(literal) == 127:
                    runs.extend([127, *literal])
                    literal.clear()
                literal.append(ink)
    if literal:
        runs.extend([len(literal), *literal])
    return bytes([*runs, 0])


def shield(sg, pm4, phase):
    width = 16  # SG24 uses two logical columns per native pixel.
    spans = [(5, width - 5), (3, 6), (2, 4), (1, 3), (0, 2), (0, 1), (0, 1), (0, 1)]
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
                ink = 0xc0 | sum((10, 5)[lane] for lane in indexes)
            else:
                mask = sum(3 << (6 - 2*lane) for lane in indexes)
                clear = 255 ^ mask
                ink = mask if pm4 else mask & 0x55
            offset = y * 32 + column
            if clear == 0:
                yield f'        lda #{ink}\n        sta {offset},x\n'
            else:
                yield f'        lda {offset},x\n        anda #{clear}\n        ora #{ink}\n        sta {offset},x\n'


def overlap(sg, repeat, blue_background=False):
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
    elif blue_background:
        yield '        eora #$aa\n'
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
        if blue_background:
            yield '        eora #$aa\n'
        yield '        anda #15\n        ora ,s\n' if sg else '        anda ,s\n        ora 1,s\n'
        if blue_background:
            yield '        eora #$aa\n'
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
    picture = earth(sg, pm4, alternate_palette=alternate)
    Path(bitmap).write_bytes(picture)
    if pm4:
        Path(bitmap).with_name("earth-runs.bin").write_bytes(packed_earth(picture))
    with Path(assembler).open('a') as out:
        out.writelines(overlap(sg, int(repeat), not (sg or pm4 or alternate)))
        out.write("""
/* X = framebuffer base, count, seven-byte source/x/y/stride/rows/overlap entries. */
.section .text.orbital_sprites,"ax",@progbits
.globl orbital_sprites
orbital_sprites:
        pshs x,y,u
        leas -9,s
        ldd ,x
        std 6,s
        ldb 2,x
        stb 8,s
        lbeq .Lbatch_done
        leax 3,x
.Lbatch_sprite:
        ldd ,x
        std 2,s
        ldb 3,x
        clra
        lslb
        rola
        lslb
        rola
        lslb
        rola
        lslb
        rola
        lslb
        rola
        pshs d
        ldb 2,x
        lsrb
        lsrb
        clra
        addd ,s++
        addd 6,s
        std ,s
        tst 6,x
        beq .Lbatch_opaque
        ldd 4,x
        std 4,s
        pshs x
        leax 2,s
        jsr orbital_sprite_overlay
        puls x
        bra .Lbatch_next
.Lbatch_opaque:
        lda 5,x
        sta 4,s
        ldb 4,x
        cmpb #2
        beq .Lbatch_words2
        cmpb #4
        beq .Lbatch_words4
        cmpb #8
        beq .Lbatch_words8
        pshs x
        leax 2,s
        jsr @WIDE_KERNEL@
        bra .Lbatch_return
.Lbatch_words2:
        pshs x
        leax 2,s
        jsr sprite_words_2
        bra .Lbatch_return
.Lbatch_words4:
        pshs x
        leax 2,s
        jsr @MID_KERNEL@
        bra .Lbatch_return
.Lbatch_words8:
        pshs x
        leax 2,s
        jsr sprite_words_8
.Lbatch_return:
        puls x
.Lbatch_next:
        leax 7,x
        dec 8,s
        lbne .Lbatch_sprite
.Lbatch_done:
        leas 9,s
        puls x,y,u,pc
""".replace('@WIDE_KERNEL@','sprite_words_16' if sg else 'sprite_words_8')
   .replace('@MID_KERNEL@','sprite_words_8' if sg else 'sprite_words_4'))
        for phase in range(2 if sg else 4):
            name = f'orbital_shield_{phase}'
            out.write(f'\n.section .text.{name},"ax",@progbits\n.globl {name}\n{name}:\n')
            out.writelines(shield(sg, pm4, phase))
            out.write('        rts\n')


if __name__ == '__main__':
    main()
