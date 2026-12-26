#!/usr/bin/env python3
"""Pixel, static-page, real-key and returning-firmware checks for the HDB tour."""
import argparse,hashlib,json,os,shutil
from pathlib import Path
from coco import CoCo,RunnerError
from smoke import symbols
from bench_measure import monitor,ticks,delta_cycles
from std_disk_gate import prepare,release
from hdbdos import firmware,ide_image
ROOT=Path(__file__).resolve().parents[1]
GEOMETRY=[(128,96,1),(128,96,2),(128,192,1),(128,192,2),(256,192,1),(64,32,3),(64,64,4),(64,96,4),(64,192,4)]
def pixels(data,w,h,kind):
 out=[]
 for y in range(h):
  for x in range(w):
   if kind==1:value=(data[y*(w//8)+x//8]>>(7-x%8))&1
   elif kind==2:value=(data[y*(w//4)+x//4]>>((3-x%4)*2))&3
   elif kind==3:value=(data[(y//2)*32+x//2]>>(3-((y%2)*2+x%2)))&1
   else:value=(data[y*32+x//2]>>(3-x%2))&1
   out.append(bool(value))
 return out

def expected(index,page,foreground,background):
 w,h,kind=GEOMETRY[index]
 glyphs={g[0]:g[1:]for g in page['glyphs']};header={g[0]:g[1:]for g in page['label_glyphs']}
 fg=(foreground&1)if kind==1 else(foreground&3)if kind==2 else bool(foreground&15)
 bg=(background&1)if kind==1 else(background&3)if kind==2 else bool(background&15)
 out=[bg]*(w*h);ink=set()
 for code,x,y,cw,ch,sx,dh,is_header in page['placements']:
  rows=header[code]if is_header else glyphs[code]
  for yy in range(dh):
   for xx in range(cw*sx):
    if rows[yy*ch//dh]&(128>>(xx//sx)):
     assert x+xx<w and y+yy<h,'clipped ink'
     coordinate=(y+yy)*w+x+xx
     assert coordinate not in ink,'overlapping glyph ink'
     ink.add(coordinate);out[coordinate]=fg
 return out

def native_pixels(data,w,h,kind):
 if kind!=2:return pixels(data,w,h,kind)
 return [(data[y*(w//4)+x//4]>>((3-x%4)*2))&3 for y in range(h)for x in range(w)]

def verify_layout(index,pages):
 w,h,_=GEOMETRY[index];phrases={}
 for page in pages:
  sx,sy=page['scale_x'],page['scale_y']
  assert page['height']>=3 and not page['proportional']
  if index in (5,6):assert (page['font'],page['width'],page['height'])==('Udzu 3x3 microfont',3,3)
  if index in (7,8):assert (page['width'],page['height'])==(3,5)
  if index==4:
   assert all(g[1]%2==0 for g in page['placements']),'odd PMODE 4 character start'
   assert sx==sy==(2 if page['columns']==16 else 1)
  assert sx*256//w==sy*192//h,'font dots are not square'
  cells=[];phrase=phrases.setdefault((page.get('columns',0),sx),[])
  for code,x,y,cw,ch,scale,dh,header in page['placements']:
   assert scale==sx and dh==ch*sy and ch>=3
   assert cw==page['width'],'variable glyph-cell width'
   expected_advance=(cw+1)*sx
   if index==4:expected_advance=(expected_advance+1)&~1
   assert page['advance']==expected_advance
   # Cells may include clipped trailing blank columns; the pixel oracle below
   # independently requires every ink pixel to be in bounds and nonoverlapping.
   for ox,oy,ow,oh in cells:
    assert x>=ox+ow+sx or ox>=x+cw*sx+sx or y>=oy+oh+sy or oy>=y+dh+sy,'glyph spacing/overlap'
   cells.append((x,y,cw*sx,dh))
   if not header:phrase.append(chr(code))
  for header in (False,True):
   for y in {g[2]for g in page['placements']if bool(g[-1])==header}:
    line=sorted(g[1]for g in page['placements']if g[2]==y and bool(g[-1])==header)
    assert all(b-a==page['advance']for a,b in zip(line,line[1:])),'variable character advance'
  if index==4:
   assert page['columns']*page['advance']<=w,'column layout does not fit'
   if page['columns']==51:assert (page['width'],page['height'],page['advance'])==(3,8,4)
   else:assert page['height']==7
 for phrase in phrases.values():assert ''.join(phrase).replace(' ','')==('HELLOCRUSTACEOS!'if index>=5 else'HelloCrustáceos!')
 if index==4:assert [p['columns']for p in pages]==[16,32,40,41,51]

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--storage',choices=['ide','floppy','decb-floppy'],default='ide');p.add_argument('--build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);build=a.build.resolve();manifest=json.loads((build/'manifest.json').read_text());records=[]
 os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');original=(build/'demo.dsk').read_bytes()
 # FF50 aliases the loose RS-DOS FDC decode; keep the unused IDE probe at FF70.
 rom=firmware(out/'firmware',base=0xff70 if a.storage=='floppy'else 0xff50)if a.storage!='decb-floppy'else None
 if a.storage=='ide':
  artifact=out/'demo.img';artifact.write_bytes(ide_image({0:prepare(original)},count=1));machine_kind='hdbdos'
 else:
  artifact=out/'demo.dsk';artifact.write_bytes(prepare(original));machine_kind='hdbdos-floppy'if a.storage=='floppy'else'decb'
 with CoCo(artifact,out/'xroar.log',machine_kind,pseudo_regs=True,firmware_rom=rom)as machine:
  r=machine.remote;r.sock.settimeout(90);release(r)
  for visit in range(10):
   index=visit%9;record=manifest['modes'][index];package=Path(record['package']);labels=symbols(package/'program.map');font=json.loads((package/'fonts.json').read_text());w,h,kind=GEOMETRY[index];verify_layout(index,font['pages'])
   r.until(labels['coco_main']);entry=r.registers();ret=int.from_bytes(r.read(entry['s'],2),'big');irq=r.read(0x10c,3)
   r.write(0x2600,b'\xa5'*16);pages=[]
   if index==8:r.write(0x2702,b'\0\0')
   font_count=len(font['pages']);color_count=8 if index==8 else 1
   iterations=font_count+1+color_count if visit<9 else 1
   last_theme=None
   for number in range(iterations):
    r.until(labels['demo_render_page']);registers=r.registers();job=r.read(registers['x'],13);fg,bg,page=job[8:11]
    row_pointer=int.from_bytes(job[11:13],'big');row_colors=list(r.read(row_pointer,192))if row_pointer else []
    assert bool(row_pointer)==(index==8 and bg&15==0)
    if row_colors:assert set(row_colors)==set(range(0x80,0x100,16))
    assert page==(number%font_count if number<=font_count else 0),(record['mode'],page,number)
    assert fg!=bg
    if index>=5:assert fg&0xf0==bg&0xf0 and (fg^bg)==15
    elif kind==2:assert fg%85==bg%85==0
    else:assert {fg,bg}=={0,255}
    assert int.from_bytes(job[:2],'big')==0xe00
    size=[1536,3072,3072,6144,6144,512,2048,3072,6144][index]
    assert int.from_bytes(job[2:4],'big')==size
    runs=bytes(font['pages'][page]['runs']);assert r.read(int.from_bytes(job[4:6],'big'),len(runs))==runs
    end=int.from_bytes(r.read(registers['s'],2),'big');start=ticks(r);r.until(end);cycles=delta_cycles(start,ticks(r))
    assert r.registers()['x']==0,'render failed'
    assert r.registers()['s']==registers['s']+2 and all(r.registers()[name]==registers[name]for name in ['dp','y','u'])
    assert r.registers()['sam']&7==[3,4,5,6,6,0,2,4,6][index]
    assert r.read(0xff22,1)[0]&0xf0==[0xb0,0xc0,0xd0,0xe0,0xf0,0,0,0,0][index]
    image=r.read(0xe00,size);oracle=expected(index,font['pages'][page],fg,bg)
    if native_pixels(image,w,h,kind)!=oracle:raise RunnerError('pixel oracle mismatch: '+record['mode']+' page '+str(page))
    if row_colors:
     assert all((b&0xf0)==row_colors[offset//32]for offset,b in enumerate(image)),'SG24 scanline color mismatch'
    elif index>=5:assert all(b&0x80 and b&0x70==fg&0x70 for b in image)
    if kind==4:assert all(bool(b&8)==bool(b&2)and bool(b&4)==bool(b&1)for b in image)
    assert r.read(0x2600,16)==b'\xa5'*16,'framebuffer overrun'
    theme=(fg,bg,(r.read(0xff22,1)[0]>>3)&1,tuple(row_colors))
    if 0<number<=font_count:assert theme==last_theme,'Enter changed colors'
    if number>font_count:assert theme!=last_theme,'C did not change colors'
    last_theme=theme
    if number<len(font['pages']):(out/(record['mode']+'-'+str(page)+'.bin')).write_bytes(image)
    # A complete neutral ROM key scan must leave a stationary page unchanged.
    r.until(labels['coco_basic_poll']);monitor(r,'input reset');scanret=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(scanret)
    assert r.read(0xe00,size)==image,'page moved without a transition'
    pages.append(dict(page=page,foreground=fg,background=bg,color_set=(r.read(0xff22,1)[0]>>3)&1,row_colors=row_colors,cycles=cycles,status='PASS'))
    # Advancing the old timer by more than three seconds must NOT repaint.
    r.write(0x113,bytes([(r.read(0x113,1)[0]+200)&255]));r.breakpoint(labels['demo_render_page'])
    try:r.until(labels['coco_basic_poll'])
    finally:r.breakpoint(labels['demo_render_page'],False)
    assert r.read(0xe00,size)==image,'timed automatic advance is still active'
    if number+1<iterations:
     key=13 if number<font_count else 67
     monitor(r,f'input key {key} 1');keyret=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(keyret);monitor(r,'input reset')
   if index==8:assert {bool(p['row_colors'])for p in pages}=={False,True},'missing SG24 polarity coverage'
   r.until(labels['coco_basic_poll']);key=27 if visit==9 else 32;monitor(r,f'input key {key} 1');r.until(ret);returned=r.registers();monitor(r,'input reset')
   assert returned['s']==entry['s']+2 and returned['dp']==entry['dp']and returned['x']==0,'return/stack/DP mismatch'
   assert r.read(0x10c,3)==irq and r.registers()['sam']&7==0,'firmware state not restored'
   records.append(dict(mode=record['mode'],pages=pages,real_key=key,status='PASS'))
   print(record['mode'],len(pages),'pages PASS',flush=True)
  assert r.command('Z2,2701,1')=='OK'
  assert r.command('c')=='S05'and r.read(0x2701,1)==b'B','BREAK did not finish in BASIC'
 report=dict(status='PASS',checks=records,modes=9,mode_cycle_wrap=True,font_cycle_wrap=True,manual_controls=True,no_automatic_advance=True,returned_to_basic=True,storage=a.storage,scope='64 KiB CoCo 1/2 '+machine_kind+' in XRoar; actual keyboard; Space/Enter/C controlled pages; negative timer-advance check; unmodified Rust modules',timing='slow MC6809 cycles including firmware IRQ time; full native framebuffer paint, excludes caller setup',disk_sha256=hashlib.sha256(original).hexdigest())
 (out/'summary.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
if __name__=='__main__':main()
