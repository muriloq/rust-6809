#!/usr/bin/env python3
"""Independent FreeType comparison for every original Pixel It glyph (Pillow)."""
from pathlib import Path
import json,zipfile,io
from PIL import Image,ImageDraw,ImageFont
root=Path(__file__).resolve().parents[1]/'examples/compiled-tour/fonts/pixel-it';data=json.loads((root/'bitmaps.json').read_text());count=0
for label,ppem,top in [('5x4',8,5),('5x5',8,5),('7x5',16,7)]:
 with zipfile.ZipFile(root/(label+'.zip'))as z:font=ImageFont.truetype(io.BytesIO(z.read('pixel-it-'+label+'.ttf')),ppem)
 src=data['pixel_'+label.replace('x','_')]
 for code,*rows in src['glyphs']:
  im=Image.new('L',(8,src['height']),0);ImageDraw.Draw(im).text((0,top),chr(code),font=font,fill=255,anchor='ls')
  assert set(im.get_flattened_data())<={0,255},(label,code,'antialiasing')
  actual=[sum(128>>x for x in range(8)if im.getpixel((x,y)))for y in range(src['height'])]
  assert actual==rows,(label,chr(code),actual,rows)
  count+=1
print('PASS:',count,'Pixel It glyphs match independent FreeType rendering at native ppem')
