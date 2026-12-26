#!/usr/bin/env python3
"""Export every Orbital Patrol frame as an opaque 1-bit mask and native packs."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image
from pack_orbital_art import ACTORS,ROOT,frames,monochrome_bytes,pack

def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,default=ROOT/'build/orbital-monochrome/assets');a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    canonical=pack('pmode4');offset=0;bits=bytearray();groups={actor:[]for actor in ACTORS};rows=[]
    for actor,pose,size in frames():
        count=size*size//4;data=canonical[offset:offset+count];occupied=[(byte>>shift)&3!=0 for byte in data for shift in (6,4,2,0)]
        raw=bytes(sum(int(occupied[start+bit])<<(7-bit)for bit in range(8))for start in range(0,len(occupied),8))
        stem=f'{actor.split("/")[-1]}-{pose}';(out/(stem+'.1bpp')).write_bytes(raw)
        image=Image.new('1',(size,size));image.putdata([255 if pixel else 0 for pixel in occupied]);image.save(out/(stem+'.png'));groups[actor].append(image)
        rows.append(dict(actor=actor,pose=pose,width=size,height=size,offset=len(bits),bytes=len(raw),foreground_pixels=sum(occupied),mask=stem+'.1bpp',png=stem+'.png'))
        bits.extend(raw);offset+=count
    assert offset==len(canonical) and len(bits)==1216
    (out/'sprites.1bpp').write_bytes(bits)
    for mode in ['pmode3','pmode4','sg24-orig']:(out/(mode+'.bin')).write_bytes(monochrome_bytes(pack(mode, original_colors=mode=='pmode3'),mode))
    for actor,images in groups.items():
        sequence=[images[i]for i in [0,1,2,1]]if actor=='dragon'else images
        sequence[0].save(out/(actor.split('/')[-1]+'.gif'),save_all=True,append_images=sequence[1:],duration=160,loop=0,disposal=2,optimize=False)
    report=dict(sprites=8,frames=len(rows),format='opaque MSB-first 1bpp; 1=foreground, 0=background; no transparency',mask_bytes=len(bits),foreground_pixels=sum(row['foreground_pixels']for row in rows),sha256=hashlib.sha256(bits).hexdigest(),native_ink={'pmode3':'blue on green (fixed native palette)','pmode4':'white on black','sg24-orig':'white/buff on black'},frames_manifest=rows)
    (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(out)
if __name__=='__main__':main()
