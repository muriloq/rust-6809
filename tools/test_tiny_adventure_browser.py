#!/usr/bin/env python3
"""Verify live mixed-mode images, footer scrolling and physical browser arrows."""
import argparse,hashlib,json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image
from ebdt_disk import read_files
from smoke import symbols
from test_tiny_adventure_graphics import scenes_from_csv,expected_footer,text_rows,decoded_images
from test_mixed_sg24_pmode4_browser import verify_capture

def verify_black_borders(path):
 im=Image.open(path).convert('RGB')
 # Leave four displayed pixels for the composite filter at active edges.
 for box in [(8,8,632,44),(8,436,632,472),(8,48,60,432),(580,48,632,432)]:
  assert max(max(pixel)for pixel in im.crop(box).getdata())<=20,('border is not black',path.name,box)

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--disk',type=Path);p.add_argument('--language',choices=['en','pt-BR'],default='pt-BR');p.add_argument('--output',type=Path,required=True);a=p.parse_args();build=a.build.resolve();disk=a.disk.resolve()if a.disk else build/'test.dsk';out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);disk_data=disk.read_bytes();files=decoded_images(read_files(disk_data));labels=symbols(build/'program.map');binary=(build/'test.bin').read_bytes();start=int.from_bytes(binary[3:5],'big');address=next(v for k,v in labels.items()if k.endswith('FONT_5X7'));at=address-start+5;font=binary[at:at+1568];assert len(font)==1568;story=scenes_from_csv(files['STORYPT.CSV'if a.language=='pt-BR'else'STORY.CSV']['data']);events=[];url='https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos&-no-vo-scale-60hz'
 with sync_playwright()as p:
  browser=p.chromium.launch(headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1400,'height':1100});page.goto(url,wait_until='domcontentloaded',timeout=60000);page.wait_for_function('typeof Module!=="undefined" && typeof Module.FS!=="undefined" && document.querySelector("#machine").value=="7"',timeout=60000);page.wait_for_timeout(2500)
  page.context.set_offline(True);page.route('**/*',lambda route:route.abort());page.locator('input[type=file][onchange="file_input_onload(this,load_type.disk,0)"]').set_input_files(str(disk));page.evaluate('(s)=>Module.ccall("wasm_queue_basic",null,["string"],[s])','RUN"TEST"\r');canvas=page.locator('canvas')
  def ram():return bytes(page.evaluate('()=>{Module.ccall("write_snapshot","number",["string"],["probe.ram"]);return Array.from(Module.FS.readFile("probe.ram").slice(0,0x4000));}'))
  def lines_for(tag):
   if tag=='LANGUAGE':return ['Português / English?','[1] Português','[2] English']
   data=story[tag];lines=[data['text']]
   for i,(_,text)in enumerate(data['options']):
    lines.append(f'[{i}] {text}')
   return lines
  def wait_frame(tag,top,name):
   end=time.monotonic()+120
   while time.monotonic()<end:
    state=ram();actual_tag=state[0x2608:0x2618].split(b'\0')[0].decode('ascii',errors='replace');position=int.from_bytes(state[0x2618:0x261a],'big');image=2 if tag=='LANGUAGE'else story[tag]['image'];expected=files[f'SC{image:02}.SG']['data']+expected_footer(font,lines_for(tag),top)
    if actual_tag==tag and state[0x261d]==1 and state[0x261c]==0 and position==top and state[0xe00:0x2600]==expected:
     page.wait_for_timeout(120);path=out/(name+'.png');canvas.screenshot(path=str(path));verify_capture(path,expected);verify_black_borders(path);assert Image.open(path).convert('RGB').getpixel((73,337))==(0,31,0),'footer background must be dark green';events.append(dict(tag=tag,scroll=top,image=image,actual_raster=True));print(name,'PASS',flush=True);return
    page.wait_for_timeout(100)
   canvas.screenshot(path=str(out/'failed.png'));(out/'failed.ram').write_bytes(ram());raise AssertionError(('frame mismatch',tag,top,name))
  def press(key):canvas.focus();page.keyboard.press(key,delay=120)
  wait_frame('LANGUAGE',0,'language');press('1'if a.language=='pt-BR'else'2');wait_frame('BEGINNING',0,'beginning')
  # The old illustration remains intact throughout blocking CSV/image reads.
  old_picture=files[f'SC{story["BEGINNING"]["image"]:02}.SG']['data']
  press('0');end=time.monotonic()+30
  while time.monotonic()<end:
   state=ram()
   if state[0x261d]==0 and state[0x2608:0x2618].split(b'\0')[0]==b'ENTRY':
    assert state[0xe00:0x2000]==old_picture,'illustration changed before staging completed'
    page.wait_for_timeout(300);assert ram()[0xe00:0x2000]==old_picture
    canvas.screenshot(path=str(out/'loading.png'));assert Image.open(out/'loading.png').convert('RGB').getpixel((73,337))==(0,31,0),'loading footer must also be dark green';break
   page.wait_for_timeout(40)
  else:raise AssertionError('preserved-picture loading state not observed')
  # RLE redraw is shorter than screenshot capture. Pause only the emulated
  # CPU (host Pause key) during phase 3; VDG keeps refreshing the blank screen.
  end=time.monotonic()+30
  while time.monotonic()<end:
   phase=page.evaluate('()=>{Module.ccall("write_snapshot","number",["string"],["probe.ram"]);const r=Module.FS.readFile("probe.ram");return [r[0x2600],r[0x261d]];}')
   if phase==[3,0]:
    page.keyboard.press('Pause');page.wait_for_timeout(100);state=ram()
    assert state[0x2600]==3 and state[0x261d]==0,'CPU pause missed redraw phase'
    assert state[0x400:0x600]==b'\x80'*512
    canvas.screenshot(path=str(out/'redraw-black.png'));im=Image.open(out/'redraw-black.png').convert('RGB')
    assert max(max(pixel)for pixel in im.crop((8,8,632,472)).getdata())<=20,'redraw blank must be black'
    page.keyboard.press('Pause');break
   page.wait_for_timeout(10)
  else:raise AssertionError('black redraw phase not observed')
  wait_frame('ENTRY',0,'entry')
  borders=[]
  for index in range(8):
   page.wait_for_timeout(37);path=out/f'border-{index}.png';canvas.screenshot(path=str(path));im=Image.open(path).convert('RGB')
   borders.append(b''.join(im.crop(box).tobytes()for box in [(0,0,640,48),(0,432,640,480),(0,48,64,432),(576,48,640,432)]))
  assert all(frame==borders[0]for frame in borders),'overscan borders flicker across frames'
  press('ArrowDown');wait_frame('ENTRY',1,'down');press('ArrowUp');wait_frame('ENTRY',0,'up')
  press('Space');wait_frame('ENTRY',min(4,max(0,len(text_rows(lines_for('ENTRY')))-4)),'entry-options');press('ArrowLeft');wait_frame('ENTRY',0,'entry-restored');press('Space');wait_frame('ENTRY',min(4,max(0,len(text_rows(lines_for('ENTRY')))-4)),'entry-options-again');press('0');wait_frame('DROP',0,'drop')
  press('q');end=time.monotonic()+20
  while time.monotonic()<end:
   state=ram()
   if state[0x261d]==0 and state[0x3e10:0x3e11]==b'B':break
   text=''.join(chr((b&63)+64 if(b&63)<32 else(b&63))for b in state[0x400:0x600])
   if state[0x261d]==0 and 'OK'in text:break
   page.wait_for_timeout(100)
  else:raise AssertionError('BASIC prompt missing')
  canvas.screenshot(path=str(out/'basic.png'));browser.close()
 (out/'summary.json').write_text(json.dumps(dict(status='PASS',language=a.language,physical_browser_arrows=True,retained_scroll=True,immediate_choices=True,actual_raster_pixel_oracle=True,correct_cropped_images=True,no_title=True,no_blank_separators=True,dark_green_background=True,four_text_rows=True,old_image_preserved_during_loading=True,stable_borders=True,black_borders=True,black_redraw=True,returned_to_basic=True,disk_sha256=hashlib.sha256(disk_data).hexdigest(),events=events),indent=2)+'\n');print(out/'summary.json')
if __name__=='__main__':main()
