#!/usr/bin/env python3
"""Host checks for fixed panel sampling and SG pair quantization."""
import json,subprocess,sys,tempfile,unittest
from pathlib import Path
from PIL import Image
from convert_sprites import sheet,PANELS,encode,PALETTE,dragon_frames,invader_sheet,INVADERS,ROOT,MODES,visible_inks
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
 def test_invader_sheet_matches_packed_assets(self):
  root=ROOT/'examples/sprites'
  frames=invader_sheet(ROOT/'examples/orbital-patrol/assets/invaders.webp')
  self.assertEqual([name for name,_ in frames],[f'{name}-{pose}' for name in INVADERS for pose in range(1,5)])
  packed=root/'generated/invaders'
  palettes=json.loads((packed/'frames.json').read_text())['first_frame_inks']
  for name,frame in frames:
   self.assertEqual(frame.size,(16,16))
   self.assertIsNotNone(frame.getbbox())
   self.assertIn(0,frame.getchannel('A').getextrema())
   actor,pose=name.rsplit('-',1)
   for mode in MODES:
    allowed=tuple(palettes[actor][mode])
    data,mask,preview=encode(frame,mode,None if pose=='1' else allowed)
    with self.subTest(name=name,mode=mode):
     self.assertEqual(data,(packed/f'{name}.{mode}').read_bytes())
     self.assertEqual(preview.getchannel('A').tobytes(),frame.getchannel('A').tobytes())
     if pose=='1':self.assertEqual(visible_inks(data,mode),allowed)
     else:self.assertTrue(set(visible_inks(data,mode)).issubset(allowed))
     if mask:self.assertEqual(mask,(packed/f'{name}.mask').read_bytes())
 def test_pmode3_restricts_new_colors(self):
  later=Image.new('RGBA',(4,1))
  later.putdata([(255,255,0,255),(0,0,255,255),(255,0,0,255),(0,0,0,0)])
  data,_,preview=encode(later,'pmode3',(2,3))
  self.assertEqual(data,bytes([0b11_10_11_00]))
  self.assertEqual(preview.getchannel('A').tobytes(),later.getchannel('A').tobytes())
 def test_animated_dragon_source(self):
  colors=[(220,20,20,255),(20,220,20,255),(20,20,220,255)]
  poses=[Image.new('RGBA',(4,4),color) for color in colors]
  with tempfile.TemporaryDirectory() as tmp:
   folder=Path(tmp)
   poses[0].save(folder/'dragon.webp',save_all=True,append_images=poses[1:],lossless=True,duration=100)
   self.assertEqual([frame.getpixel((0,0)) for frame in dragon_frames(folder)],colors)
 def test_all_sources_regenerate(self):
  with tempfile.TemporaryDirectory() as tmp:
   output=Path(tmp)
   subprocess.run([sys.executable,str(ROOT/'tools/convert_sprites.py'),'--output',tmp],check=True)
   checked=ROOT/'examples/sprites/generated'
   files=[file.relative_to(output) for file in output.rglob('*') if file.is_file()]
   for name in files:
    with self.subTest(asset=name):
     self.assertEqual((output/name).read_bytes(),(checked/name).read_bytes())
   for subdir in (Path('.'),Path('invaders')):
    meta=json.loads((output/subdir/'frames.json').read_text())
    for row in meta['frames']:
     name=row['name'];actor,pose=name.rsplit('-',1)
     for mode in MODES:
      data=(output/subdir/f'{name}.{mode}').read_bytes()
      inks=visible_inks(data,mode)
      allowed=tuple(meta['first_frame_inks'][actor][mode])
      with self.subTest(asset=name,mode=mode):
       if pose=='1':self.assertEqual(inks,allowed)
       else:self.assertTrue(set(inks).issubset(allowed))
if __name__=='__main__':unittest.main()
