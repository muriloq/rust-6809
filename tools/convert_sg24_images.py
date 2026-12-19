#!/usr/bin/env python3
"""Encode image assets as canonical CoCo SG24 bytes and an RS-DOS gallery disk.
Requires Pillow and NumPy. RGB previews approximate the eight VDG ink colors;
actual composite colors depend on the machine/emulator video settings.
"""
import argparse,hashlib,json,zipfile
from pathlib import Path
import numpy as np
from PIL import Image,ImageOps,ImageDraw
from ebdt_disk import disk_image,read_files
PALETTE=np.array([(0,255,0),(255,255,0),(0,0,255),(255,0,0),(255,255,255),(0,255,255),(255,0,255),(255,128,0)],dtype=np.float64)
WEIGHTS=np.array([0.299,0.587,0.114])
# All realizable color pairs: both pixels are black or the SAME native ink.
COLORS=np.array([[PALETTE[c]if mask&2 else np.zeros(3),PALETTE[c]if mask&1 else np.zeros(3)]for c in range(8)for mask in range(4)])
def encode(image):
 reference=ImageOps.pad(image.convert('RGB'),(256,192),method=Image.Resampling.LANCZOS,color='black')
 pixels=np.asarray(reference.resize((64,192),Image.Resampling.BOX),dtype=np.float64)
 errors=np.zeros((193,66,3));output=bytearray(6144)
 for y in range(192):
  reverse=bool(y&1);direction=-1 if reverse else 1
  for pair in (range(31,-1,-1)if reverse else range(32)):
   x=pair*2;order=[1,0]if reverse else[0,1];first,second=order
   wanted=pixels[y,x:x+2]+errors[y,x+1:x+3]
   # Include first-dot horizontal diffusion while choosing a realizable pair.
   residual0=wanted[first]-COLORS[:,first]
   wanted1=wanted[second]+residual0*(7/16)
   residual1=wanted1-COLORS[:,second]
   cost=(residual0**2*WEIGHTS).sum(axis=1)+(residual1**2*WEIGHTS).sum(axis=1)
   # Keep near-neutral source pixels neutral instead of introducing RGB speckle.
   source_pair=pixels[y,x:x+2].mean(axis=0)
   if np.ptp(source_pair)<18:cost[:16]=np.inf;cost[20:]=np.inf
   chosen=int(cost.argmin());ink,mask=divmod(chosen,4)
   output[y*32+pair]=0x80|(ink<<4)|(0x0a if mask&2 else 0)|(0x05 if mask&1 else 0)
   for at,residual in [(x+first,residual0[chosen]),(x+second,residual1[chosen])]:
    errors[y+1,at+1]+=residual*(5/16)
    errors[y+1,at+1-direction]+=residual*(3/16)
    errors[y+1,at+1+direction]+=residual*(1/16)
   # First pixel's horizontal error was already included in the candidate.
   target=x+second+direction
   if 0<=target<64:errors[y,target+1]+=residual1[chosen]*(7/16)
 return bytes(output)
def decode(data):
 assert len(data)==6144
 pixels=np.zeros((192,64,3),dtype=np.uint8)
 for y in range(192):
  for pair in range(32):
   b=data[y*32+pair];assert b&128 and (b>>2)&3==b&3
   ink=PALETTE[(b>>4)&7].astype(np.uint8)
   # Decode the actual VDG half-row selection, independently of the encoder.
   left,right=(8,4)if y%12<6 else(2,1)
   if b&left:pixels[y,pair*2]=ink
   if b&right:pixels[y,pair*2+1]=ink
 return Image.fromarray(pixels).resize((256,192),Image.Resampling.NEAREST)
def gallery(count):
 # Disk BASIC handles LOADM; SG24 uses 32 fresh bytes per video scanline.
 lines=[
 '10 PCLEAR 7:CLEAR 200,&H3EFF',
 '20 I=1:M=PEEK(&HFF22)',
 '30 F$="SC"+RIGHT$("0"+MID$(STR$(I),2),2)+".BIN":LOADM F$',
 '40 POKE &HFF22,PEEK(&HFF22) AND 7',
 '50 POKE &HFFC0,0:POKE &HFFC3,0:POKE &HFFC5,0',
 '60 FOR B=0 TO 6:POKE &HFFC6+2*B,0:NEXT B',
 '70 POKE &HFFC7,0:POKE &HFFC9,0:POKE &HFFCB,0',
 '80 POKE &H2606,I',
 '90 A$=INKEY$:IF A$="" THEN 90',
 '100 IF A$="Q" THEN 150',
 f'110 IF ASC(A$)=8 THEN I=I-1:IF I<1 THEN I={count}',
 f'120 IF ASC(A$)<>8 THEN I=I+1:IF I>{count} THEN I=1',
 '130 GOTO 30',
 '150 POKE &HFF22,M:POKE &HFFC0,0:POKE &HFFC2,0:POKE &HFFC4,0',
 '160 FOR B=0 TO 6:POKE &HFFC6+2*B,0:NEXT B:POKE &HFFC9,0',
 '170 CLS:PRINT "SG24 GALLERY":POKE &H2606,0:END',
 ]
 return ('\r'.join(lines)+'\r').encode('ascii')
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);sources=sorted(a.source.glob('*.png'));assert sources,'no PNG files';files=[];records=[];previews=[]
 for index,source in enumerate(sources,1):
  original=source.read_bytes();image=Image.open(source);raw=encode(image);name=f'SC{index:02d}';binary=b'\0\x18\0\x0e\0'+raw+b'\xff\0\0\0\0';assert len(binary)==6154
  (out/(source.stem+'.sg24')).write_bytes(raw);(out/(name+'.BIN')).write_bytes(binary);preview=decode(raw);preview.save(out/(source.stem+'-sg24.png'));previews.append(preview);files.append((name+'.BIN',2,0,binary));records.append(dict(source=source.name,source_sha256=hashlib.sha256(original).hexdigest(),source_size=list(image.size),raw=source.stem+'.sg24',decb=name+'.BIN',preview=source.stem+'-sg24.png',raw_sha256=hashlib.sha256(raw).hexdigest()));print(source.name,'->',name+'.BIN',flush=True)
 disk=disk_image([('TEST.BAS',0,255,gallery(len(files)))]+files);(out/'sg24-gallery.dsk').write_bytes(disk);decoded=read_files(disk)
 for name,_,_,data in files:assert decoded[name]['data']==data
 sheet=Image.new('RGB',(4*272,((len(previews)+3)//4)*220),'#202020');draw=ImageDraw.Draw(sheet)
 for i,preview in enumerate(previews):x=(i%4)*272+8;y=(i//4)*220+8;sheet.paste(preview,(x,y));draw.text((x,y+194),sources[i].stem,fill='white')
 sheet.save(out/'contact-sheet.png')
 report=dict(status='CONVERTED',count=len(records),native_size=[64,192],pixel_dots=[4,1],stride=32,buffer_bytes=6144,canonical_pair_bits=True,color_restriction='one of eight inks shared by each horizontal pair, plus black',dithering='serpentine pair-constrained error diffusion, neutral-preserving',aspect='4:3 reference with letterboxing; SG24 pixels expanded 4x1 in previews',preview_palette=PALETTE.astype(int).tolist(),disk_sha256=hashlib.sha256(disk).hexdigest(),images=records);(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
 (out/'README.txt').write_text('SG24 / CoCo 1 and 2\n\nMount sg24-gallery.dsk in floppy drive 0; RUN"TEST".\nSpace/any key: next picture. Left: previous. Q: BASIC.\n\n*.sg24: raw 6144-byte canonical framebuffer, 192 rows x 32 bytes.\nSCxx.BIN: same image with DECB LOADM header, address $0E00.\nPNG/contact sheet: 256x192 display previews, native 4x1 pixel shape.\nEight native inks + black; neighbors in each horizontal pair share ink.\nComposite colors vary with machine/emulator settings.\nOriginal input images are not modified.\n',encoding='utf-8')
 archive=out/'sg24-images.zip'
 with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED)as z:
  for path in sorted(out.iterdir()):
   if path!=archive and path.is_file():z.write(path,path.name)
 print(archive)
if __name__=='__main__':main()
