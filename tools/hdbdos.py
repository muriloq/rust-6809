#!/usr/bin/env python3
"""Pinned HDB-DOS LBA firmware and 512-byte IDE containers for existing .dsk volumes."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from ebdt_disk import disk_image

ROOT=Path(__file__).resolve().parents[1]
SECTORS=35*18
VOLUME_BYTES=SECTORS*256


def ide_image(volumes,count=4,offset=0):
    if not 1<=count<=256 or offset<0 or offset+count*SECTORS>2**24:raise ValueError('invalid IDE volume count/24-bit sector range')
    if set(volumes)-set(range(count)):raise ValueError('volume outside declared image')
    image=bytearray((offset+count*SECTORS)*512);empty=disk_image([])
    for number in range(count):
        data=volumes.get(number,empty)
        if len(data)!=VOLUME_BYTES:raise ValueError('expected an existing 35-track .dsk volume')
        for sector in range(SECTORS):
            start=(offset+number*SECTORS+sector)*512
            image[start:start+256]=data[sector*256:(sector+1)*256]
    return bytes(image)


def extract_volume(image,number=0,offset=0):
    if not 0<=number<=255 or offset<0 or len(image)%512:raise ValueError('invalid raw IDE image/volume')
    start=(offset+number*SECTORS)*512
    if start+SECTORS*512>len(image):raise ValueError('IDE volume not present')
    return b''.join(image[start+i*512:start+i*512+256] for i in range(SECTORS))


def firmware(out,base=0xff50,offset=0):
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    if base not in (0xff50,0xff70) or not 0<=offset<2**24:raise ValueError('unsupported IDE base or offset')
    lock=json.loads((ROOT/'toolchain.lock.json').read_text())['os9']['toolshed']
    archive=ROOT/'.tools/toolshed.tar.gz'
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=lock['sha256']:raise ValueError('toolshed archive pin mismatch; run setup_os9.py')
    source=ROOT/'.sources/toolshed';assembler=ROOT/'.sources/lwtools/lwasm/lwasm'
    equates=out/'ecb_equates.asm'
    command=[str(assembler),'-9','--symbol-dump','--no-output',*[str(source/'cocoroms'/n) for n in ['equates.asm','bas.asm','extbas.asm']]]
    with equates.open('w') as log:subprocess.run(command,stdout=log,stderr=subprocess.PIPE,check=True)
    rom=out/'hdblba.rom';command=[str(assembler),'-9','--raw','--pragma=condundefzero,nodollarlocal,noindex0tonone',str(equates),str(source/'hdbdos/hdbdos.asm'),'-DIDE','-DUSELBA','-o'+str(rom)]
    with (out/'assemble.log').open('w') as log:subprocess.run(command,cwd=source/'hdbdos',stdout=log,stderr=subprocess.STDOUT,check=True)
    data=bytearray(rom.read_bytes())
    if len(data)!=8192 or data[:2]!=b'DK' or data[0x193b:0x193d]!=b'\xff\x70':raise ValueError('unexpected pinned HDB-DOS option table')
    data[0x1938:0x193b]=offset.to_bytes(3,'big');data[0x193b:0x193d]=base.to_bytes(2,'big');rom.write_bytes(data)
    info=dict(source_pin=lock,ide_base=base,sector_offset=offset,rom_sha256=hashlib.sha256(data).hexdigest(),
              assembler_sha256=hashlib.sha256(assembler.read_bytes()).hexdigest(),command=command,
              source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [source/'hdbdos/hdbdos.asm',*[source/'cocoroms'/n for n in ['equates.asm','bas.asm','extbas.asm']]]})
    (out/'firmware.json').write_text(json.dumps(info,indent=2)+'\n');return rom


def main():
    p=argparse.ArgumentParser(__doc__);sub=p.add_subparsers(dest='command',required=True)
    make=sub.add_parser('prepare');make.add_argument('--disk',type=Path,required=True);make.add_argument('--output',type=Path,required=True);make.add_argument('--volumes',type=int,default=4);make.add_argument('--sector-offset',type=lambda s:int(s,0),default=0);make.add_argument('--ide-base',type=lambda s:int(s,0),default=0xff50)
    get=sub.add_parser('extract');get.add_argument('--image',type=Path,required=True);get.add_argument('--disk',type=Path,required=True);get.add_argument('--volume',type=int,default=0);get.add_argument('--sector-offset',type=lambda s:int(s,0),default=0)
    args=p.parse_args()
    if args.command=='extract':
        if args.disk.exists():p.error('refusing to overwrite an existing extracted disk')
        args.disk.write_bytes(extract_volume(args.image.read_bytes(),args.volume,args.sector_offset));return
    if args.output.exists():p.error('use a fresh output directory')
    args.output.mkdir(parents=True);firmware(args.output,args.ide_base,args.sector_offset)
    image=ide_image({0:args.disk.read_bytes()},args.volumes,args.sector_offset);(args.output/'miniide.img').write_bytes(image)
    (args.output/'image.json').write_text(json.dumps(dict(volumes=args.volumes,sector_offset=args.sector_offset,physical_sector_bytes=512,logical_sector_bytes=256,source_disk_sha256=hashlib.sha256(args.disk.read_bytes()).hexdigest(),image_sha256=hashlib.sha256(image).hexdigest()),indent=2)+'\n')
    print(args.output/'miniide.img')


if __name__=='__main__':main()
