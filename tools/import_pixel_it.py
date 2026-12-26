#!/usr/bin/env python3
"""Lossless native-grid conversion of the three original Pixel It faces.

Requires fonttools only for regeneration. Normal builds consume committed JSON.
Original ZIPs and readmes stay intact; no glyph/accent design is changed.
"""
from pathlib import Path
import argparse,hashlib,json,zipfile,io,sys
ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/'examples/compiled-tour/fonts/pixel-it'
sys.path.insert(0,str(ROOT/'tools'))
from import_console_fonts import winding

def outputs():
 from fontTools.ttLib import TTFont
 from fontTools.pens.recordingPen import DecomposingRecordingPen
 result={};sources=[]
 for face,grid,body_w,upload in [('5x4',128,4,19800592),('5x5',128,5,19800589),('7x5',64,5,19800590)]:
  archive=ASSETS/(face+'.zip');blob=archive.read_bytes()
  with zipfile.ZipFile(io.BytesIO(blob))as z:
   font=TTFont(io.BytesIO(z.read(f'pixel-it-{face}.ttf')));readme=z.read('readme.txt').decode('utf-8')
  assert 'No Derivatives'in readme and 'by-nc-nd/3.0/'in readme
  cmap=font.getBestCmap();gs=font.getGlyphSet();top=font['hhea'].ascent//grid;bottom=font['hhea'].descent//grid;glyphs=[];widths={}
  assert font['head'].unitsPerEm==1024 and len(cmap)==99
  for code,name in sorted(cmap.items()):
   pen=DecomposingRecordingPen(gs);gs[name].draw(pen);contours=[];contour=[];points=[]
   for op,args in pen.value:
    assert op in ('moveTo','lineTo','closePath')
    if op=='moveTo':contour=[args[0]];points.extend(args)
    elif op=='lineTo':contour.extend(args);points.extend(args)
    else:contours.append(contour);contour=[]
   assert all(x%grid==y%grid==0 and x>=0 and bottom*grid<=y<=top*grid for x,y in points)
   width=max((int(x//grid)for x,y in points),default=0);widths[str(code)]=width
   assert width<=8
   rows=[sum(128>>x for x in range(width)if winding(contours,(x+.5)*grid,(top-y-.5)*grid))for y in range(top-bottom)]
   glyphs.append([code,*rows])
  result['pixel_'+face.replace('x','_')]=dict(font='Pixel It! '+face,author='Maria Beatrice Barberis / Domus Vestae LLC (NOW IN TIME)',license='CC-BY-NC-ND-3.0',width=body_w,height=top-bottom,body_height=top,glyphs=glyphs,glyph_widths=widths,accents=False)
  sources.append(dict(face=face,upload=upload,sha256=hashlib.sha256(blob).hexdigest(),license='CC-BY-NC-ND-3.0',ttf_sha256=hashlib.sha256(zipfile.ZipFile(io.BytesIO(blob)).read(f'pixel-it-{face}.ttf')).hexdigest()))
 return json.dumps(result,indent=2)+'\n',sources

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--check',action='store_true');a=p.parse_args();text,sources=outputs();path=ASSETS/'bitmaps.json'
 if a.check:assert path.read_text()==text,'stale Pixel It tables'
 else:path.write_text(text)
 manifest=dict(url='https://nowintime.itch.io/pixel-it-gameboy-font',bundled_license='CC-BY-NC-ND-3.0',page_metadata_license='CC-BY-NC-ND-4.0',note='The included readme states 3.0, while itch page metadata states 4.0. Keep all original notices; data used only for this noncommercial demo.',sources=sources)
 if a.check:assert json.loads((ASSETS/'sources.json').read_text())==manifest
 else:(ASSETS/'sources.json').write_text(json.dumps(manifest,indent=2)+'\n')
 print('PASS: 297 original Pixel It glyphs, native outlines and pinned sources')
if __name__=='__main__':main()
