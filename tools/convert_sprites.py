#!/usr/bin/env python3
"""Regenerate borrowed native frames; Pillow supports PNG and WebP inputs."""
import argparse,json
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
PALETTE=[(0,255,0),(255,255,0),(0,0,255),(255,0,0),(255,224,160),(0,255,255),(255,0,255),(255,128,0)]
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
def encode(im,mode):
 w,h=im.size;unit={'pmode3':4,'pmode4':8,'sg24':2}[mode];data=bytearray();mask=bytearray();preview=Image.new('RGBA',im.size)
 for y in range(h):
  row=[im.getpixel((x,y))for x in range(w)]
  if mode=='sg24':
   for x in range(0,w,2):
    pair=row[x:x+2];inks=[min(range(8),key=lambda i:error(c,PALETTE[i]))if c[3]>=128 else None for c in pair];candidates=[i for i in inks if i is not None];ink=min(candidates,key=lambda i:sum(error(c,PALETTE[i])for c in pair if c[3]>=128))if candidates else 0
    bits=sum((10 if j==0 else 5)for j,i in enumerate(inks)if i is not None);data.append(128|(ink<<4)|bits)
    for j,i in enumerate(inks):preview.putpixel((x+j,y),(*PALETTE[ink],255)if i is not None else(0,0,0,0))
  else:
   colors=[(0,0,0),(255,255,255)]if mode=='pmode4'else[(0,255,0),(255,255,0),(0,0,255),(255,0,0)]
   codes=[0 if c[3]<128 else (1 if mode=='pmode4' else min(range(1,4),key=lambda i:error(c,colors[i])))for c in row]
   for x in range(0,w,unit):
    value=0;and_value=0
    for j in range(unit):
     code=codes[x+j]if x+j<w else 0;value|=code<<((unit-1-j)*(8//unit))
     if code==0:and_value|=1<<(unit-1-j)
    data.append(value)
    if mode=='pmode4':mask.append(and_value)
   for x,c in enumerate(codes):preview.putpixel((x,y),(*colors[c],255 if row[x][3]>=128 else 0))
 return bytes(data),bytes(mask),preview
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--assets',type=Path,default=ROOT/'examples/sprites');p.add_argument('--sheets',type=Path,default=ROOT/'docs');p.add_argument('--output',type=Path,default=ROOT/'examples/sprites/generated');p.add_argument('--invaders',action='store_true');a=p.parse_args()
 def source(name):
  return next(p for p in a.assets.glob(name+'.*') if p.suffix.lower() in ('.png','.webp'))
 if a.invaders:
  emit(invader_sheet(source('invaders')),a.output/'invaders',
       dict(columns=INVADER_COLUMNS,rows=INVADER_ROWS),4)
  return
 dragons=[Image.open(source('dragon-'+str(i))).convert('RGBA')for i in range(1,4)]
 boxes=[im.getchannel('A').getbbox()for im in dragons];box=(min(b[0]for b in boxes),min(b[1]for b in boxes),max(b[2]for b in boxes),max(b[3]for b in boxes))
 frames=[(f'dragon-{i+1}',im.crop(box).resize((32,32),Image.Resampling.NEAREST))for i,im in enumerate(dragons)]
 for name in ['spider','wasp']:
  path=next(p for p in a.sheets.glob(name+'-sheet.*') if p.suffix.lower() in ('.png','.webp'));frames.extend((f'{name}-{i+1}',im)for i,im in enumerate(sheet(path)))
 emit(frames,a.output,dict(shared_dragon_crop=box,panels=PANELS),len(frames))

def emit(frames,output,meta,columns):
 output.mkdir(parents=True,exist_ok=True)
 preview=Image.new('RGBA',(columns*64,((len(frames)+columns-1)//columns)*4*64),(24,24,24,255))
 meta['frames']=[]
 for index,(name,im)in enumerate(frames):
  x=(index%columns)*64
  y=(index//columns)*4*64
  preview.alpha_composite(im.resize((64,64),Image.Resampling.NEAREST),(x,y))
  meta['frames'].append(dict(name=name,size=im.size))
  for row,mode in enumerate(['pmode3','pmode4','sg24'],1):
   data,mask,out=encode(im,mode);(output/(name+'.'+mode)).write_bytes(data)
   if mask:(output/(name+'.mask')).write_bytes(mask)
   preview.alpha_composite(out.resize((64,64),Image.Resampling.NEAREST),(x,y+row*64))
 preview.save(output/'preview.png');(output/'frames.json').write_text(json.dumps(meta,indent=2)+'\n')
if __name__=='__main__':main()
