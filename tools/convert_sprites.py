#!/usr/bin/env python3
"""Regenerate borrowed native frames; Pillow supports PNG and WebP inputs."""
import argparse,json
from pathlib import Path
from PIL import Image,ImageSequence
ROOT=Path(__file__).resolve().parents[1]
PALETTE=[(0,255,0),(255,255,0),(0,0,255),(255,0,0),(255,224,160),(0,255,255),(255,0,255),(255,128,0)]
PMODE3_COLORS=PALETTE[:4]
MODES=('pmode3','pmode4','sg24')
# Interior grid bounds, measured on the original 1344 x 756 sheets; 16 equal cells.
PANELS=[(112,134,357,379),(403,134,648,379),(695,134,940,379),(987,134,1232,379)]
INVADERS=('crab','beetle','scorpion','mantis','defender')
INVADER_COLUMNS=((72,230),(259,417),(446,604),(633,791))
INVADER_ROWS=((114,253),(310,452),(507,645),(701,840),(894,1046))

def sample_panel(im, bounds):
 l,t,r,b=bounds
 frame=Image.new('RGBA',(16,16))
 for y in range(16):
  for x in range(16):
   c=im.getpixel((int(l+(x+.5)*(r-l)/16),int(t+(y+.5)*(b-t)/16)))
   frame.putpixel((x,y),(*c[:3],255 if max(c[:3])>65 else 0))
 return frame

def sheet(path):
 im=Image.open(path).convert('RGBA')
 if im.size!=(1344,756):raise ValueError('sheet must be 1344 x 756')
 return [sample_panel(im,bounds) for bounds in PANELS]

def invader_sheet(path):
 im=Image.open(path).convert('RGBA')
 if im.size!=(864,1152):raise ValueError('Invaders sheet must be 864 x 1152')
 return [(f'{name}-{i}',sample_panel(im,(left,top,right,bottom)))
         for name,(top,bottom) in zip(INVADERS,INVADER_ROWS,strict=True)
         for i,(left,right) in enumerate(INVADER_COLUMNS,1)]
def error(a,b):return sum((x-y)**2 for x,y in zip(a[:3],b[:3]))
def encode(im,mode,inks=None):
 w,h=im.size;unit={'pmode3':4,'pmode4':8,'sg24':2}[mode];data=bytearray();mask=bytearray();preview=Image.new('RGBA',im.size)
 for y in range(h):
  row=[im.getpixel((x,y))for x in range(w)]
  if mode=='sg24':
   choices=range(len(PALETTE)) if inks is None else inks
   for x in range(0,w,2):
    pair=row[x:x+2];pair_inks=[min(choices,key=lambda i:error(c,PALETTE[i]))if c[3]>=128 else None for c in pair];candidates=[i for i in pair_inks if i is not None];ink=min(candidates,key=lambda i:sum(error(c,PALETTE[i])for c in pair if c[3]>=128))if candidates else 0
    bits=sum((10 if j==0 else 5)for j,i in enumerate(pair_inks)if i is not None);data.append(128|(ink<<4)|bits)
    for j,i in enumerate(pair_inks):preview.putpixel((x+j,y),(*PALETTE[ink],255)if i is not None else(0,0,0,0))
  else:
   colors=[(0,0,0),(255,255,255)]if mode=='pmode4'else PMODE3_COLORS
   choices=range(1,4) if inks is None else inks
   codes=[0 if c[3]<128 else (1 if mode=='pmode4' else min(choices,key=lambda i:error(c,colors[i])))for c in row]
   for x in range(0,w,unit):
    value=0;and_value=0
    for j in range(unit):
     code=codes[x+j]if x+j<w else 0;value|=code<<((unit-1-j)*(8//unit))
     if code==0:and_value|=1<<(unit-1-j)
    data.append(value)
    if mode=='pmode4':mask.append(and_value)
   for x,c in enumerate(codes):preview.putpixel((x,y),(*colors[c],255 if row[x][3]>=128 else 0))
 return bytes(data),bytes(mask),preview

def visible_inks(data,mode):
 if mode=='pmode3':
  return tuple(sorted({(byte>>shift)&3 for byte in data for shift in (0,2,4,6)}-{0}))
 if mode=='sg24':
  return tuple(sorted({(byte>>4)&7 for byte in data if byte&15}))
 return (1,) if any(data) else ()

def source(folder,*names):
 for name in names:
  candidates={path.suffix.lower():path for path in sorted(folder.glob(name+'.*')) if path.is_file()}
  for suffix in ('.webp','.png'):
   if suffix in candidates:
    return candidates[suffix]
 raise FileNotFoundError(f'{folder}: no WebP or PNG for {", ".join(names)}')

def dragon_frames(assets):
 animation=assets/'dragon.webp'
 if animation.is_file():
  with Image.open(animation) as im:
   if im.n_frames!=3:
    raise ValueError(f'{animation}: expected three animation frames')
   return [frame.convert('RGBA') for frame in ImageSequence.Iterator(im)]
 frames=[]
 for pose in range(1,4):
  with Image.open(source(assets,f'dragon-{pose}')) as im:
   frames.append(im.convert('RGBA'))
 return frames

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--assets',type=Path,default=ROOT/'examples/orbital-patrol/assets');p.add_argument('--sheets',type=Path);p.add_argument('--output',type=Path,default=ROOT/'examples/sprites/generated');p.add_argument('--invaders',action='store_true',help='regenerate only the Invaders assets');a=p.parse_args()
 if a.invaders:
  emit_invaders(a.assets,a.output)
  return
 dragons=dragon_frames(a.assets)
 boxes=[im.getchannel('A').getbbox()for im in dragons];box=(min(b[0]for b in boxes),min(b[1]for b in boxes),max(b[2]for b in boxes),max(b[3]for b in boxes))
 frames=[(f'dragon-{i+1}',im.crop(box).resize((32,32),Image.Resampling.NEAREST))for i,im in enumerate(dragons)]
 for name in ['spider','wasp']:
  path=source(a.sheets or a.assets,name,name+'-sheet')
  frames.extend((f'{name}-{i+1}',im)for i,im in enumerate(sheet(path)))
 emit(frames,a.output,dict(shared_dragon_crop=box,panels=PANELS),len(frames))
 emit_invaders(a.assets,a.output)

def emit_invaders(assets,output):
  emit(invader_sheet(source(assets,'invaders')),output/'invaders',
       dict(columns=INVADER_COLUMNS,rows=INVADER_ROWS),4)

def emit(frames,output,meta,columns):
 output.mkdir(parents=True,exist_ok=True)
 preview=Image.new('RGBA',(columns*64,((len(frames)+columns-1)//columns)*4*64),(24,24,24,255))
 meta['frames']=[];palettes=meta['first_frame_inks']={}
 for index,(name,im)in enumerate(frames):
  x=(index%columns)*64
  y=(index//columns)*4*64
  preview.alpha_composite(im.resize((64,64),Image.Resampling.NEAREST),(x,y))
  meta['frames'].append(dict(name=name,size=im.size))
  actor,pose=name.rsplit('-',1)
  inks=palettes.setdefault(actor,{})
  for row,mode in enumerate(MODES,1):
   data,mask,out=encode(im,mode,inks.get(mode))
   if pose=='1':
    inks[mode]=visible_inks(data,mode)
    if not inks[mode]:
     raise ValueError(f'{name}: first frame has no visible colors in {mode}')
   (output/(name+'.'+mode)).write_bytes(data)
   if mask:(output/(name+'.mask')).write_bytes(mask)
   preview.alpha_composite(out.resize((64,64),Image.Resampling.NEAREST),(x,y+row*64))
 preview.save(output/'preview.png');(output/'frames.json').write_text(json.dumps(meta,indent=2)+'\n')
if __name__=='__main__':main()
