#!/usr/bin/env python3
"""Build and package the PMODE 3 game and its separate record I/O program."""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from ebdt_disk import disk_image, read_files

ROOT = Path(__file__).resolve().parents[1]
def loader(size,entry):
    return (
        '10 POKE &H7F80,1\r'
        '20 PCLEAR 1:CLEAR 200,&H25FF\r'
        '30 LOADM "SCORES.BIN":EXEC\r'
        '40 CLEAR 200,&H43FF:PCLEAR 8\r'
        '50 FOR N=0 TO 51:POKE &H4C80+N,PEEK(&H7F80+N):NEXT N\r'
        '60 LOADM "BANK.BIN":OPEN "R",#1,"PROGRAM.DAT",256\r'
        '70 FIELD #1,255 AS A$,1 AS B$\r'
        f'80 FOR I=1 TO {size//256}:GET #1,I\r'
        '90 V=VARPTR(A$):POKE &H26F0,PEEK(V+2):POKE &H26F1,PEEK(V+3)\r'
        '100 POKE &H26F2,&H4D+I-1:POKE &H26F3,0:EXEC &H2500\r'
        '110 NEXT I:CLOSE #1\r'
        f'120 EXEC &H{entry:X}\r'
        '130 IF PEEK(&H4C80)<>2 THEN 160\r'
        '140 FOR N=0 TO 51:POKE &H7F80+N,PEEK(&H4C80+N):NEXT N\r'
        '150 GOTO 20\r'
        '160 POKE &H4C40,66:END\r'
    ).encode()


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
    parser.add_argument('--output',type=Path,default=ROOT/'build/orbital-patrol')
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)

    def build(item):
        name, feature = item
        folder = out/name
        command = [sys.executable,'tools/cargo_coco.py','--manifest-path',
                   'examples/orbital-patrol/Cargo.toml','--target','decb',
                   '--release','--output',str(folder)]
        if feature:
            command += ['--features',feature,'--decb-dp-page','0x26']
        else:
            command += ['--all-ram','--graphics-double-buffer']
        with (out/(name+'.log')).open('w') as log:
            subprocess.run(command,cwd=ROOT,stdout=log,stderr=log,check=True)
        binary = payload(folder,0x7f80 if feature else 0xfe00)
        print(name,len(binary)-10,'loaded bytes',flush=True)
        return binary

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        game,overlay = pool.map(build,(('game',None),('scores','scores-io')))
    staged = read_files((out/'game/test.dsk').read_bytes())
    program = staged['PROGRAM.DAT']['data']
    entry = int.from_bytes(game[-2:],'big')
    files = [
        ('DEMO.BAS',0,255,loader(len(program),entry)),('TEST.BAS',0,255,b'10 RUN "DEMO"\r'),
        ('BANK.BIN',2,0,staged['BANK.BIN']['data']),('PROGRAM.DAT',1,0,program),
        ('SCORES.BIN',2,0,overlay),
        ('SCORES.DAT',1,0,bytes(512)),
    ]
    disk = disk_image(files)
    contents = read_files(disk)
    for name,_,_,data in files:
        assert contents[name]['data'] == data
    artifact = out/'orbital-patrol.dsk'
    artifact.write_bytes(disk)
    manifest = dict(disk_sha256=hashlib.sha256(disk).hexdigest(),mode='pmode3',
                    viewport=[128,192],framebuffer_bytes=12288,heap_bytes=0,
                    game_bytes=len(game)-10,scores_overlay_bytes=len(overlay)-10,
                    score_records=5,route_count=18)
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(artifact)


if __name__ == '__main__':
    main()
