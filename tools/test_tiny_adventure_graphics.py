#!/usr/bin/env python3
"""Exercise PMODE4/40 gameplay with physical keyboard matrix events in XRoar."""
import argparse,hashlib,json,os,shutil
from pathlib import Path
from coco import CoCo
from smoke import symbols
from bench_measure import monitor
from std_disk_gate import prepare,release
ROOT=Path(__file__).resolve().parents[1]
def run(build,out,route,storage='decb',language='en',mode='pmode4',combined=None):
 out.mkdir(parents=True,exist_ok=False);disk=(combined or build/'test.dsk').read_bytes();(out/'demo.dsk').write_bytes(disk);(out/'test.dsk').write_bytes(prepare(disk));labels=symbols(build/'program.map');rom=None
 os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
 if storage=='hdbdos-floppy':
  from hdbdos import firmware
  rom=firmware(out/'firmware',base=0xff70)
 with CoCo(out/'test.dsk',out/'xroar.log',storage,pseudo_regs=True,firmware_rom=rom)as machine:
  r=machine.remote;r.sock.settimeout(90);release(r);
  if combined:
   vector=int.from_bytes(r.read(0xa000,2),'big');r.until(vector);monitor(r,'input reset')
   end=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(end);r.until(vector)
   value=ord('2' if mode=='sg24' else '1');monitor(r,f'input key {value} 1')
   for _ in range(128):
    end=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(end)
    if r.registers()['a']==value:monitor(r,'input reset');break
    r.until(vector)
   else:raise AssertionError('mode menu key was not accepted')
  r.until(labels['std_banked_start']);entry=r.registers();events=[];r.until(labels['tiny_game_video_ready']);background=0x8f if mode=='sg24'else 255;assert r.read(0xe00,6144)==bytes([background])*6144,'video was not cleared before loading the story'

  def tag():return r.read(0x2608,16).split(b'\0')[0].decode('ascii')
  def ready(expected=None):
   r.until(labels['tiny_game_waiting']);regs=r.registers();assert regs['sam']&0x8000;assert regs['sam']&7==6;assert(regs['sam']>>3)&127==7
   if expected:assert tag()==expected,(tag(),expected)
   frame=r.read(0xe00,6144);assert frame[0]==background and frame[-1]==background,'background is not light green';assert any(b!=background for b in frame),'missing black text';events.append(dict(tag=tag(),sha256=hashlib.sha256(frame).hexdigest(),stack=regs['s']));
   if mode=='pmode4':assert all(frame[y*32+1:y*32+31]==b'\xff'*30 for y in range(25,35)),'missing blank line after title'
   else:
    assert r.read(0xff22,1)[0]&0xf8==0,'SG24 PIA mode not selected'
    assert all(b&128 and b&0x70==0 and (b>>2)&3==b&3 for b in frame),'SG24 color or pair encoding'
    assert all(frame[y*32:(y+1)*32]==bytes([background])*32 for y in range(72,107)),'missing blank line after title'
   if expected=='ENTRY' and language=='en' and mode=='pmode4':
    # PMODE4/40: 6x10 cells at (8,15); body begins at cell row 2.
    # ENTRY has 3 story rows, a gap, option 0, a gap, then option 1.
    for row in [5,7]:
     assert all(frame[y*32+1:y*32+31]==b'\xff'*30 for y in range(15+row*10,25+row*10)),'missing blank line'
    for row in [6,8]:
     assert any(b!=255 for y in range(15+row*10,25+row*10)for b in frame[y*32+1:y*32+31]),'missing option'
   (out/'frame.bin').write_bytes(frame);return frame
  def poll():r.until(labels['coco_basic_poll'])
  def key(value):
   poll();monitor(r,'input reset')
   for _ in range(128):
    end=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(end);released=r.registers()['b']==0;poll()
    if released:break
   monitor(r,f'input key {value} 1')
   for _ in range(128):
    end=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(end)
    if r.registers()['b']==value:monitor(r,'input reset');return
    poll()
   raise AssertionError(('physical key not accepted',value))
  ready('LANGUAGE');key(ord('1' if language=='pt-BR' else '2'))
  r.until(labels['coco_std_open']);opened=r.read(r.registers()['x'],16).split(b'\0')[0].lower();assert opened==(b'storypt.csv' if language=='pt-BR' else b'story.csv'),('wrong language file',opened)
  first=ready('BEGINNING')
  if language=='pt-BR':
   font=next(value for name,value in labels.items()if name.endswith('FONT_3X8' if mode=='sg24' else 'FONT_5X7'))
   # First paragraph starts 'Você é'; accents must each occupy ONE cell.
   for column,character in [(3,'ê'),(5,'é')]:
    if mode=='sg24':
     glyph=r.read(font+(ord(character.upper())-32)*8,8)
     for y in range(35):
      for x in range(4):
       px=2+column*4+x;py=107+y;b=first[py*32+px//2];bit=(8 if px%2==0 else 4)if py%12<6 else(2 if px%2==0 else 1)
       ink=y<32 and x<3 and bool(glyph[y//4]&(128>>x))
       assert bool(b&bit)==(not ink),('SG24 accent',character,x,y)
    else:
     glyph=r.read(font+(ord(character)-32)*7,7)
     for y in range(10):
      for x in range(6):
       px=8+column*6+x;actual=(first[(35+y)*32+px//8]>>(7-px%8))&1
       ink=y<7 and x<5 and bool(glyph[y]&(128>>x))
       assert actual==int(not ink),('UTF-8 glyph mismatch',character,x,y)
  if mode=='sg24':
   key(32);assert ready('BEGINNING')!=first,'SG24 did not scroll';key(8);assert ready('BEGINNING')==first,'SG24 did not retain hidden text'
  key(ord('9'));assert ready('BEGINNING')==first,'invalid choice changed scene';key(13);assert ready('BEGINNING')==first,'Enter selected an option'
  for choice,destination in route:
   key(ord(choice));ready(destination)
  if route:
   if route[-1][1]=='DROP':key(13);ready('DROP')
   key(13)
  else:key(ord('Q'))
  r.until(labels['std_banked_resume']);returned=r.registers();assert returned['s']==entry['s']and returned['dp']==entry['dp'];assert int.from_bytes(r.read(labels['coco_exit_status'],2),'big')==0
  assert r.command('Z2,3e10,1')=='OK';assert r.command('c')=='S05'and r.read(0x3e10,1)==b'B';assert not r.registers()['sam']&0x8000
 report=dict(status='PASS',storage=storage,language=language,mode=mode,combined_menu=bool(combined),physical_keyboard=True,immediate_choices=True,light_green_background=True,clear_on_video_entry=True,blank_line_after_title=True,blank_lines_between_options=True,invalid_choice=True,returned_to_basic=True,events=events,disk_sha256=hashlib.sha256(disk).hexdigest());(out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');print(out.name,'PASS',flush=True);return report
if __name__=='__main__':
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--storage',choices=['decb','hdbdos-floppy'],default='decb');p.add_argument('--language',choices=['en','pt-BR'],default='en');a=p.parse_args();run(a.build.resolve(),a.output.resolve(),[('0','ENTRY'),('0','DROP')],a.storage,a.language)
