#!/usr/bin/env python3
"""Host checks for fixed panel sampling and SG pair quantization."""
import tempfile,unittest
from pathlib import Path
from PIL import Image
from convert_sprites import sheet,PANELS,encode,PALETTE
class Assets(unittest.TestCase):
 def test_panels(self):
  im=Image.new('RGBA',(1344,756),'white')
  for n,(l,t,r,b)in enumerate(PANELS):
   for y in range(16):
    for x in range(16):
     im.putpixel((int(l+(x+.5)*(r-l)/16),int(t+(y+.5)*(b-t)/16)),(100+n,x,y,255) if x else (0,0,0,255))
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'sheet.png';im.save(path);frames=sheet(path)
  for n,f in enumerate(frames):
   self.assertEqual(f.size,(16,16));self.assertEqual(f.getpixel((0,0))[3],0)
   for y in range(16):
    for x in range(1,16):self.assertEqual(f.getpixel((x,y)),(100+n,x,y,255))
 def test_pmode3_hardware_indices(self):
  im=Image.new('RGBA',(4,1));im.putdata([(255,255,0,255),(0,0,255,255),(255,0,0,255),(0,0,0,0)])
  data,_,_=encode(im,'pmode3');self.assertEqual(data,bytes([0x6c]))
 def test_pair_error_and_tie(self):
  im=Image.new('RGBA',(2,1));im.putpixel((0,0),(*PALETTE[0],255));im.putpixel((1,0),(*PALETTE[3],255));data,_,_=encode(im,'sg24');self.assertEqual(data,b'\x8f')
  im.putpixel((0,0),(250,0,0,255));data,_,_=encode(im,'sg24');self.assertEqual(data,b'\xbf')
  im.putpixel((1,0),(0,0,0,0));data,_,_=encode(im,'sg24');self.assertEqual(data,b'\xba')
if __name__=='__main__':unittest.main()
