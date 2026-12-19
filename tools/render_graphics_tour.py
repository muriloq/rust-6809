#!/usr/bin/env python3
"""Render verified native VRAM snapshots at 4:3 (ideal RGB, not composite artifacts)."""
import argparse,hashlib,json,struct,zlib
from pathlib import Path
from test_graphics_tour import GEOMETRY,native_pixels
INKS=[(0,200,50),(240,235,0),(30,70,235),(230,30,30),(240,235,210),(0,210,220),(215,20,220),(240,120,20)]
def png(path,rows):
 height=len(rows);width=len(rows[0])//3
 def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
 path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(b'\0'+r for r in rows),9))+chunk(b'IEND',b''))
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--checks',type=Path,required=True);a=p.parse_args()
 report=json.loads((a.checks/'summary.json').read_text());assert report['status']=='PASS'
 assert hashlib.sha256((a.build/'demo.dsk').read_bytes()).hexdigest()==report['disk_sha256']
 tiles=[];pmode4=[]
 for i,record in enumerate(report['checks'][:9]):
  mode=record['mode'];w,h,kind=GEOMETRY[i]
  page_numbers=sorted({r['page']for r in record['pages']})
  for page in page_numbers:
   path=a.checks/f'{mode}-{page}.bin'
   if not path.exists():continue
   state=next(r for r in record['pages']if r['page']==page);data=path.read_bytes();values=native_pixels(data,w,h,kind)
   def color(x,y):
    value=values[y*w+x]
    if i>=5:
     offset=(y//2)*32+x//2 if i==5 else y*32+x//2
     return INKS[(data[offset]>>4)&7]if value else(0,0,0)
    if kind==2:return INKS[int(value)+(4 if state['color_set']else 0)]
    return INKS[4 if state['color_set']else 0]if value else(0,0,0)
   rows=[b''.join(bytes(color(x*w//512,y*h//384))for x in range(512))for y in range(384)]
   png(a.build/f'{mode}-{page}-preview.png',rows)
   if page==(1 if i in (5,6)else 0):tiles.append(rows)
   if i==4:pmode4.append(rows)
 assert len(tiles)==9
 png(a.build/'preview.png',[b''.join(tiles[group*3+x][y]for x in range(3))for group in range(3)for y in range(384)])
 png(a.build/'pmode4-preview.png',[row for tile in pmode4 for row in tile])
if __name__=='__main__':main()
