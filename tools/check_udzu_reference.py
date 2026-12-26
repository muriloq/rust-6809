#!/usr/bin/env python3
"""Check all 52 transcribed Udzu glyphs against the pinned reference (Pillow)."""
from PIL import Image
from pathlib import Path
import json
base=Path(__file__).resolve().parents[1]/'crates/coco-graphics/fonts/udzu';source=json.loads((base/'glyphs.json').read_text());im=Image.open(base/'reference.png').convert('RGB');g=source['grid']
for category,ystart in [('letters',g['letter_y']),('symbols',g['symbol_y'])]:
 for i,(code,rows)in enumerate(source[category].items()):
  actual=[]
  for y in range(3):
   row=0
   for x in range(3):
    # Check every pixel of each magnified reference dot, including its edges.
    colors={im.getpixel((g['x']+i*g['step']+(g.get('symbol_x_offsets',{}).get(code,0)if category=='symbols'else 0)+x*g['dot']+xx,ystart+y*g['dot']+yy))for yy in range(g['dot'])for xx in range(g['dot'])}
    assert len(colors)==1,(code,x,y,colors)
    if next(iter(colors))==(0,0,0):row|=4>>x
    else:assert colors=={(255,255,255)}
   actual.append(row)
  assert rows==actual,(code,rows,actual)
print('PASS: all 52 Udzu source glyphs match the complete 9x reference blocks')
