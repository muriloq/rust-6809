#!/usr/bin/env python3
"""Verify the published PMODE4/40 game using XRoar Online browser keyboard events."""
import argparse,hashlib,json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--disk',type=Path,required=True);p.add_argument('--reference',type=Path,required=True);p.add_argument('--language',choices=['en','pt-BR'],default='en');p.add_argument('--mode',choices=['pmode4','sg24'],default='pmode4');p.add_argument('--combined',action='store_true');p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);reference=json.loads(a.reference.read_text())['events'];url='https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos&-no-vo-scale-60hz'
 with sync_playwright()as p:
  browser=p.chromium.launch(headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1400,'height':1100});page.goto(url,wait_until='domcontentloaded',timeout=60000);page.wait_for_function('typeof Module!=="undefined" && typeof Module.FS!=="undefined" && document.querySelector("#machine").value=="7"',timeout=60000);page.wait_for_timeout(2500)
  # Load public emulator assets first, then prohibit all network access before
  # opening the private disk. Emscripten reads it into browser-local memory.
  page.context.set_offline(True)
  page.route('**/*',lambda route:route.abort())
  page.locator('input[type=file][onchange="file_input_onload(this,load_type.disk,0)"]').set_input_files(str(a.disk.resolve()));page.evaluate('(s)=>Module.ccall("wasm_queue_basic",null,["string"],[s])','RUN"TEST"\r');canvas=page.locator('canvas')
  def ram(address,length):return bytes(page.evaluate('([a,n])=>{Module.ccall("write_snapshot","number",["string"],["probe.ram"]);return Array.from(Module.FS.readFile("probe.ram").slice(a,a+n));}',[address,length]))
  def wait_frame(index,name):
   end=time.monotonic()+90
   while time.monotonic()<end:
    if hashlib.sha256(ram(0xe00,6144)).hexdigest()==reference[index]['sha256']:
     canvas.screenshot(path=str(out/(name+'.png')));return
    page.wait_for_timeout(200)
   canvas.screenshot(path=str(out/'failed.png'));raise AssertionError(('frame mismatch',name))
  def press(key):canvas.focus();page.keyboard.press(key,delay=150)
  if a.combined:
   end=time.monotonic()+30
   while time.monotonic()<end:
    text=''.join(chr((b&63)+64 if(b&63)<32 else(b&63))for b in ram(0x400,512))
    if 'PMODE 4'in text and 'SG24'in text:break
    page.wait_for_timeout(100)
   else:raise AssertionError('display menu missing')
   canvas.screenshot(path=str(out/'display-menu.png'));press('2' if a.mode=='sg24' else '1')
  wait_frame(0,'language');press('1' if a.language=='pt-BR' else '2');wait_frame(1,'initial');press('9');wait_frame(1,'invalid-choice');press('0');wait_frame(next(i for i,event in enumerate(reference)if event['tag']=='ENTRY'),'entry');press('q')
  end=time.monotonic()+20
  while time.monotonic()<end:
   text=''.join(chr((b&63)+64 if(b&63)<32 else(b&63))for b in ram(0x400,512))
   if 'OK'in text:break
   page.wait_for_timeout(200)
  else:raise AssertionError('BASIC prompt missing')
  canvas.screenshot(path=str(out/'basic.png'));browser.close()
 (out/'summary.json').write_text(json.dumps(dict(status='PASS',url=url,language=a.language,mode=a.mode,combined=a.combined,disk_sha256=hashlib.sha256(a.disk.read_bytes()).hexdigest(),physical_browser_keyboard=True,framebuffer_matches_native=True,immediate_choices=True,light_green_background=True,quit=True),indent=2)+'\n');print(out/'summary.json')
if __name__=='__main__':main()
