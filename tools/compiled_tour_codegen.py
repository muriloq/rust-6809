#!/usr/bin/env python3
"""Validated static draw plans for the full-speed, per-character ASM tour."""
import argparse,json,math
from pathlib import Path
from compile_fonts import generate,GEOMETRY

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--mode',choices=GEOMETRY,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--pixel',action='store_true');a=p.parse_args();out=a.output;mode=a.mode;w,h,kind=GEOMETRY[mode];ppb=(8,4,2,2)[kind];px,py=256//w,192//h;unit=math.gcd(px,py);sx,sy=py//unit,px//unit
 fonts={n:json.loads((out/(n+'.json')).read_text())for n in ['header','tiny','large']}
 fonts.update(json.loads((out/'pixel-it.json').read_text()))
 variants=[('tiny',1,51 if mode=='pmode4'else 0),('large',1,40 if mode=='pmode4'else 0)]
 if mode=='pmode4':variants=[('tiny',1,51),('large',2,16),('large',1,32),('large',1,40),('large',1,41)]
 if a.pixel:variants=[(f,1,40 if mode=='pmode4'else 0)for f in ['pixel_5_4','pixel_5_5','pixel_7_5']]
 def phrase_for(face):
  return 'HELLO CRUSTACEOS!'if kind>=2 else 'Hello Crustaceos!'if face.startswith('pixel_')else 'Hello Crustáceos!'
 # Compile each face/zoom once; grids reuse the same glyph instructions.
 generated={};cellwidths={};rust=['use crate::DrawOp;'];metadata=[]
 for face,zoom,columns in [('header',1,0),*variants]:
  key=(face,zoom)
  if key in generated:continue
  src=fonts[face];text='0123456789PX 'if face=='header'else phrase_for(face)
  # Include the right blank margin in opaque cells; aligned full bytes need
  # no read/modify/write, especially important for magnified semigraphics.
  pad=8 if mode=='pmode4'and zoom==2 else src['width']+1 if mode=='pmode4'else math.ceil((src['width']+1)/(ppb//math.gcd(sx,ppb)))*(ppb//math.gcd(sx,ppb))
  assert pad<=8 and pad>src['width']
  compiled=dict(src,width=pad);cellwidths[key]=pad*sx*zoom
  prefix=f'{mode}_{face}_{zoom}';asm,module,manifest=generate(compiled,mode,text,prefix,2 if mode=='pmode4'else ppb,sx*zoom,sy*zoom)
  (out/(prefix+'.S')).write_text(asm)
  # Runtime has direct routine pointers; it needs neither bitmap nor lookup.
  names=[r['symbol']for r in manifest['routines']]
  rust+=['unsafe extern "C" {']+[f'fn {name}(p:*const coco_graphics::compiled_font::GlyphPacket);'for name in names]+['}']
  generated[key]=manifest
 for face,zoom,columns in variants:
  src=fonts[face];fw,fh=src['width'],src['height'];xs,ys=sx*zoom,sy*zoom;gw,gh=fw*xs,fh*ys
  alignment=2 if mode=='pmode4'else ppb;cellwidth=cellwidths[(face,zoom)];advance=((cellwidth+alignment-1)//alignment)*alignment
  if columns in (16,32):advance=16 if columns==16 else 8
  viewport=min(w,columns*advance)if columns else w
  phrase=phrase_for(face)
  remaining=phrase;lines=[]
  while remaining:
   n=min(len(remaining),(viewport-cellwidth)//advance+1);assert n>0
   if n<len(remaining)and ' 'in remaining[:n]:n=remaining[:n].rindex(' ')or n
   lines.append(remaining[:n]);remaining=remaining[n:].lstrip()
  header_h=5*sy;header_gap=sy;available=h-header_h-header_gap;per_page=max(1,(available+ys)//(gh+ys));assert gh<=available
  for start in range(0,len(lines),per_page):
   chunk=lines[start:start+per_page];placements=[]
   label=('P'+face.split('_')[1]+'X'+face.split('_')[2]if face.startswith('pixel_')else f'{fw}X{5 if face=="tiny"else fh}')+(f' {columns}'if columns else'')
   header_adv=cellwidths[('header',1)]
   left=((w-(len(label)*header_adv))//2)//alignment*alignment
   for i,c in enumerate(label):placements.append(dict(code=ord(c),x=left+i*header_adv,y=0,face='header',zoom=1,sx=sx,sy=sy,width=3,height=5,header=True))
   total=len(chunk)*gh+(len(chunk)-1)*ys;top=header_h+header_gap+(available-total)//2
   if kind==2:top&=~1
   for row,line in enumerate(chunk):
    line_w=(len(line)-1)*advance+cellwidth;left=((w-line_w)//2)//alignment*alignment
    for i,c in enumerate(line):placements.append(dict(code=ord(c),x=left+i*advance,y=top+row*(gh+ys),face=face,zoom=zoom,sx=xs,sy=ys,width=fw,height=fh,header=False))
   entries=[];ink=set();cells=[]
   for g in placements:
    code,x,y=g['code'],g['x'],g['y'];dw,dh=g['width']*g['sx'],g['height']*g['sy'];assert x+dw<=w and y+dh<=h and (mode!='pmode4'or x%2==0)
    assert g['sx']*256//w==g['sy']*192//h
    for ox,oy,ow,oh in cells:assert x>=ox+ow+sx or ox>=x+dw+sx or y>=oy+oh+sy or oy>=y+dh+sy,'overlapping cells or missing margin'
    cells.append((x,y,dw,dh));rows=next(v[1:]for v in fonts[g['face']]['glyphs']if v[0]==code);g['rows']=rows
    for yy in range(dh):
     for xx in range(dw):
      if rows[yy//g['sy']]&(128>>(xx//g['sx'])):assert (x+xx,y+yy)not in ink;ink.add((x+xx,y+yy))
    entry=next(r for r in generated[(g['face'],g['zoom'])]['routines']if r['code']==code and r['x_phase']==x%ppb and r['y_phase']==(y%2 if kind==2 else 0))
    g['cell_width']=cellwidths[(g['face'],g['zoom'])];assert x+g['cell_width']<=w
    offset=(y//2)*32+x//2 if kind==2 else y*(w//ppb)+x//ppb
    entries.append(f'DrawOp{{routine:{entry["symbol"]},offset:{offset}}}')
   number=len(metadata);rust.append(f'static PAGE{number}:[DrawOp;{len(entries)}]=[{",".join(entries)}];')
   metadata.append(dict(face=face,zoom=zoom,columns=columns,phrase=phrase,part=start//per_page,advance=advance,placements=placements))
 rust.append(f'pub static PAGES:[&[DrawOp];{len(metadata)}]=[{",".join("&PAGE"+str(i)for i in range(len(metadata)))}];')
 (out/'sources.list').write_text('\n'.join(f'{mode}_{face}_{zoom}.S'for face,zoom in generated)+'\n')
 (out/'plans.rs').write_text('\n'.join(rust)+'\n');(out/'plans.json').write_text(json.dumps(dict(bank='pixel'if a.pixel else'base',mode=mode,width=w,height=h,kind=kind,pages=metadata),indent=2)+'\n')
if __name__=='__main__':main()
