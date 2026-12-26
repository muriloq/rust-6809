#!/usr/bin/env python3
"""Build and package Orbital Patrol and its separate record I/O program."""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from ebdt_disk import disk_image, read_files
from all_ram import stage_gate
from smoke import symbols, validate_decb
from pack_orbital_art import MODES
from orbital_artifact import disk_name
from pack_orbital_kaiju import KAIJU_ADDRESS, kaiju_resource
from pack_orbital_ship import FONT_ADDRESS, SHIP_ADDRESS, SHIP_LIMIT, SHIP_SIZE, ship_resource

ROOT = Path(__file__).resolve().parents[1]
SCORES_PAGE = 0x3b00
BANK_GATE = 0x2800
# The ROM-mapped score overlay, its BASIC bridge and the exchange mailbox
# can overwrite game RAM below $8000. Upper game RAM survives score I/O.
SAVE_RESTORE_BYTES = 0x8000 - 0x4d00

def opening_files(out, triangle=False, *, wavetable=False, square=False, artifact=False):
    bitmap = (ROOT/'examples/orbital-patrol/generated/opening.bin').read_bytes()
    assert len(bitmap) == 0x1820
    picture = b'\0' + len(bitmap).to_bytes(2,'big') + b'\x0f\xe0' + bitmap + b'\xff\0\0\0\0'
    program = out/'intro.bin'
    generated = ROOT/'examples/orbital-patrol/generated'
    triangle_args = []
    if triangle or wavetable or square:
        score = generated/'mars-triangles.bin'
        steps = int.from_bytes(score.read_bytes()[8:10],'big')
        triangle_args = [f'-DORBITAL_TRIANGLES="{score}"', f'-DORBITAL_STEP_OFFSET={steps}',
                         f'-DORBITAL_TIMPANI="{generated / "mars-timpani.bin"}"']
    subprocess.run([str(ROOT/'.sources/mc6809/bin/mc6809-decb-clang'),'-mcpu=mc6809','-nostdlib',
                    f'-DORBITAL_PCM="{generated / "mars-pcm.bin"}"',
                    f'-DORBITAL_SCORE="{generated / "mars.bin"}"',
                    *triangle_args,
                    *(['-DORBITAL_VIOLIN=1'] if wavetable else []),
                    *(['-DORBITAL_SQUARE=1'] if square else []),
                    *(['-DORBITAL_PMODE4=1'] if artifact else []),
                    '-T'+str(ROOT/'runtime/decb-orbital-opening.ld'),
                    str(ROOT/'examples/orbital-patrol/src/opening.S'),
                    '-Wl,-Map='+str(out/'intro.map'),'-o',str(program)],
                   cwd=ROOT,check=True)
    validate_decb(program.read_bytes(),minimum=0x2800,maximum=0x3d00)
    return [('OPENING.BIN',2,0,picture), ('INTRO.BIN',2,0,program.read_bytes())]


def loader(size,entry,*,opening=True,artifact=False,banking_ship=False):
    return (
        '10 POKE &H7F80,1\r'
        # Four reserved graphics blocks keep $0e00..$25ff displayed while
        # the score overlay runs above BASIC and its temporary stack.
        f'20 PCLEAR 4:CLEAR 200,&H{SCORES_PAGE-1:X}\r'
        '30 LOADM "SCORES.BIN":EXEC\r'
        '40 CLEAR 200,&H43FF:PCLEAR 8\r'
        '50 FOR N=0 TO 51:POKE &H4C80+N,PEEK(&H7F80+N):NEXT N\r'
        '55 IF PEEK(&H4C80)=3 THEN LOADM "RESTORE.BIN":GOTO 113\r'
        + ('56 POKE &H4C7F,0\r' if artifact else '')
        + '60 LOADM "BANK.BIN":OPEN "R",#1,"PROGRAM.DAT",256\r'
        '70 FIELD #1,255 AS A$,1 AS B$\r'
        f'80 FOR I=1 TO {size//256}:GET #1,I\r'
        '90 V=VARPTR(A$):POKE &H26F0,PEEK(V+2):POKE &H26F1,PEEK(V+3)\r'
        f'100 POKE &H26F2,&H4D+I-1:POKE &H26F3,0:EXEC &H{BANK_GATE:X}\r'
        '110 NEXT I:CLOSE #1\r'
        '113 POKE &H4C60,0:POKE &H4C50,0\r'
        + ('115 IF PEEK(&H4C80)=0 THEN LOADM "OPENING.BIN":LOADM "INTRO.BIN":EXEC\r'
           if opening else '')
        + (f'117 CLEAR 32,&H{SHIP_ADDRESS-1:X}:LOADM "SHIP.BIN"\r' if banking_ship else '')
        + f'120 EXEC &H{entry:X}\r'
        '130 IF PEEK(&H4C80)<>2 THEN 160\r'
        '140 FOR N=0 TO 51:POKE &H7F80+N,PEEK(&H4C80+N):NEXT N\r'
        '150 GOTO 20\r'
        '160 SCREEN 0,0:POKE &H4C40,66:END\r'
    ).encode()


def restore_image(program, entry):
    prefix = program[:SAVE_RESTORE_BYTES]
    return b'\0' + len(prefix).to_bytes(2,'big') + b'\x4d\x00' + prefix + b'\xff\0\0' + entry.to_bytes(2,'big')


def payload(folder, maximum):
    binary = (folder/'test.bin').read_bytes()
    end = int.from_bytes(binary[1:3], 'big')
    if binary[3:5] == b'\x44\x00':
        # The flat DECB writer may select the address of the empty LUT.
        # Check the exact linked sections before correcting the load origin.
        sections = {
            cols[4]: (int(cols[0],16),int(cols[2],16))
            for line in (folder/'program.map').read_text().splitlines()
            if len(cols:=line.split()) == 5 and cols[4] in ('.dp','.coco_lut')
        }
        assert sections == {'.dp': (0x4d00,256), '.coco_lut': (0x4400,0)}
        assert binary[0x105:0x108] == bytes.fromhex('10ef8d')
        binary = binary[:3] + b'\x4d\x00' + binary[5:]
        (folder/'test.bin').write_bytes(binary)
    start = int.from_bytes(binary[3:5],'big')
    assert len(binary) == end+10 and start+end <= maximum
    for line in (folder/'program.map').read_text().splitlines():
        parts = line.split()
        if len(parts) == 5 and parts[4] == '.bss':
            assert int(parts[0],16)+int(parts[2],16) <= maximum
    return binary


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--sprite-backend',choices=['specialized','generic'],default='specialized')
    parser.add_argument('--benchmark-blitter',action='store_true',help='include a distinct render-end marker for paired A/B timing')
    parser.add_argument('--panic-locations',action=argparse.BooleanOptionalAction,default=False,
                        help='include panic source metadata, omitted by default to fit PM3/PM4 joystick support')
    parser.add_argument('--mode',choices=MODES,default='pmode3')
    parser.add_argument('--alternate-palette', action='store_true',
                        help='use the PMODE 3 alternate palette with a buff background')
    music = parser.add_mutually_exclusive_group()
    music.add_argument('--triangle-music', dest='music', action='store_const', const='triangle-music',
                       help='play the four tone voices with triangle waves (default)')
    music.add_argument('--wavetable-music', dest='music', action='store_const', const='wavetable-music',
                       help='play the four tone voices with a wavetable')
    music.add_argument('--square-music', dest='music', action='store_const', const='square-music',
                       help='play the four tone voices with square waves')
    music.add_argument('--pcm-music', dest='music', action='store_const', const=None,
                       help='use the earlier sampled drumline')
    parser.set_defaults(music='triangle-music')
    parser.add_argument('--wobble-opening', action=argparse.BooleanOptionalAction, default=True,
                        help='include the Wobblemode cover before the title (default)')
    parser.add_argument('--test-medals',action='store_true',help='shorten the lap display cycle to ten laps for testing')
    parser.add_argument('--output',type=Path)
    args = parser.parse_args()
    if args.alternate_palette and args.mode != 'pmode3':
        parser.error('--alternate-palette requires PMODE 3')
    if args.sprite_backend=="generic" and args.mode not in ("pmode3","pmode4"):parser.error("generic blitter comparison supports PMODE 3/4")
    default = ROOT/'build'/('orbital-patrol' if args.mode=='pmode3' else 'orbital-patrol-'+args.mode)
    if args.alternate_palette:
        default = ROOT/'build/orbital-patrol-pmode3-buff'
    out = (args.output or default).resolve()
    out.mkdir(parents=True,exist_ok=False)

    def build(item):
        name, feature = item
        folder = out/name
        command = [sys.executable,'tools/cargo_coco.py','--manifest-path',
                   'examples/orbital-patrol/Cargo.toml','--target','decb',
                   '--release','--output',str(folder)]
        if feature:
            command += ['--features',feature,'--decb-dp-page',hex(SCORES_PAGE>>8)]
        else:
            command += ['--all-ram','--graphics-double-buffer']
            if args.sprite_backend=="generic":command += ["--features","generic-blitter"]
            if args.benchmark_blitter:command += ["--features","blitter-ab"]
            if args.benchmark_blitter or not args.panic_locations:command += ["--no-panic-locations"]
            mode_feature = {'sg24':'sg24-double','sg24-native':'sg24','sg24-orig':'sg24'}.get(args.mode,args.mode)
            if args.mode != 'pmode3':
                command += ['--features',mode_feature]
            if args.alternate_palette:
                command += ['--features', 'pmode3-alternate-palette']
            if args.music:
                command += ['--features',args.music]
            if args.test_medals:
                command += ['--features','test-medals']
        with (out/(name+'.log')).open('w') as log:
            subprocess.run(command,cwd=ROOT,stdout=log,stderr=log,check=True)
        binary = payload(folder,0x7f80 if feature else 0xfe00)
        print(name,len(binary)-10,'loaded bytes',flush=True)
        return binary

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        game,overlay = pool.map(build,(('game',None),('scores','scores-io')))
    artifact_enemies = args.mode == 'pmode4'
    if artifact_enemies:
        addresses = symbols(out/'game/program.map')
        assert addresses['orbital_pmode4_art'] >= 0x8000, 'The phase-adjusted art must survive the score overlay'
    staged = read_files((out/'game/test.dsk').read_bytes())
    program = staged['PROGRAM.DAT']['data']
    entry = int.from_bytes(game[-2:],'big')
    restore = restore_image(program,entry)
    assert restore[5:-5] == game[5:5+len(restore)-10]
    validate_decb(restore,minimum=0x4d00,maximum=0x8000)
    banking_ship = args.mode in ('pmode3', 'pmode4')
    files = [
        ('ORBIT.BAS',0,255,loader(len(program),entry,opening=args.wobble_opening,artifact=artifact_enemies,banking_ship=banking_ship)),
        ('TITLE.BAS',0,255,loader(len(program),entry,opening=False,artifact=artifact_enemies,banking_ship=banking_ship)),
        ('TEST.BAS',0,255,b'10 RUN "TITLE"\r'),
        ('BANK.BIN',2,0,stage_gate(out,address=BANK_GATE)),('PROGRAM.DAT',1,0,program),
        ('RESTORE.BIN',2,0,restore),
        ('SCORES.BIN',2,0,overlay),
        ('SCORES.DAT',1,0,bytes(512)),
    ]
    if banking_ship:
        packed_ship = ship_resource(args.mode, alternate_palette=args.alternate_palette)
        fonts = list((out/'game/cargo').glob('mc6809-unknown-decb/release/build/**/out/orbital-font.bin'))
        assert len(fonts) == 1, 'Expected one packed Orbital font'
        packed_font = fonts[0].read_bytes()
        packed_ship = packed_ship.ljust(FONT_ADDRESS - SHIP_ADDRESS, b'\0') + packed_font
        assert len(packed_ship) <= KAIJU_ADDRESS - SHIP_ADDRESS, 'Packed font overlaps the Kaiju'
        packed_ship = (packed_ship.ljust(KAIJU_ADDRESS - SHIP_ADDRESS, b'\0')
                       + kaiju_resource(args.mode, alternate_palette=args.alternate_palette))
        ship = (b'\0' + len(packed_ship).to_bytes(2, 'big') + SHIP_ADDRESS.to_bytes(2, 'big')
                + packed_ship + b'\xff\0\0' + SHIP_ADDRESS.to_bytes(2, 'big'))
        validate_decb(ship, minimum=SHIP_ADDRESS, maximum=SHIP_LIMIT)
        files.append(('SHIP.BIN', 2, 0, ship))
    if args.wobble_opening:
        files.extend(opening_files(out, bool(args.music), wavetable=args.music=='wavetable-music',
                                   square=args.music=='square-music',artifact=artifact_enemies))
    disk = disk_image(files)
    contents = read_files(disk)
    for name,_,_,data in files:
        assert contents[name]['data'] == data
    artifact = out/disk_name(args.mode)
    artifact.write_bytes(disk)
    width = {'pmode3':128,'pmode4':256}.get(args.mode,64)
    row_repeat = {'sg24-orig':1,'sg24-native':1,'sg24-triple':3,'sg24-square':4}.get(args.mode,2)
    pmode3_art = args.mode == 'pmode3'
    manifest = dict(kaiju=banking_ship, kaiju_medals=banking_ship,
                    font_address=FONT_ADDRESS if banking_ship else None,
                    font_stride=7 if banking_ship else None,
                    font_glyph_count=len(packed_font) // 7 if banking_ship else None,
                    kaiju_size=48 if banking_ship else None,
                    ship_size=SHIP_SIZE if banking_ship else 16, ship_poses=11 if banking_ship else 2,
                    ship_step=2 if banking_ship else 1,
                    pmode3_blue_background=pmode3_art and not args.alternate_palette,
                    pmode3_alternate_palette=args.alternate_palette,disk_filename=artifact.name,entry_point='ORBIT',save_restore_bytes=len(restore)-10,monochrome_sprites=not (artifact_enemies or pmode3_art),pmode4_artifact_enemies=artifact_enemies,artifact_phase_reset=artifact_enemies,sprite_ink=None if pmode3_art else 3 if artifact_enemies else 4,disk_sha256=hashlib.sha256(disk).hexdigest(),mode=args.mode,sprite_backend=args.sprite_backend,blitter_ab=args.benchmark_blitter,
                    panic_locations=args.panic_locations and not args.benchmark_blitter,triangle_music=args.music=='triangle-music',
                    wavetable_music=args.music=='wavetable-music',square_music=args.music=='square-music',
                    music_voices=5 if args.music else 3, timpani_pcm=bool(args.music), wobble_opening=args.wobble_opening,
                    opening_footer="semigraphics" if args.wobble_opening else None,
                    viewport=[width,192],framebuffer_bytes=12288,heap_bytes=0,
                    game_bytes=len(game)-10,scores_overlay_bytes=len(overlay)-10,
                    joystick_ports=['right','left'],joystick_activation='fire',joystick_shield=['down','fire'],
                    score_records=5,route_count=18,sprite_row_repeat=row_repeat,lap_cycle=10 if args.test_medals else 100)
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(artifact)


if __name__ == '__main__':
    main()
