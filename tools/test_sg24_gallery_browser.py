#!/usr/bin/env python3
"""Verify SG24 gallery disk using offline XRoar browser keyboard events."""
import argparse,json,time,hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--assets',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();assets=a.assets.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);meta=json.loads((assets/'manifest.json').read_text());url='https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos&-no-vo-scale-60hz'
 with sync_playwright()as p:
  browser=p.chromium.launch(headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1400,'height':1100});page.goto(url,wait_until='domcontentloaded',timeout=60000);page.wait_for_function('typeof Module!=="undefined" && typeof Module.FS!=="undefined" && document.querySelector("#machine").value=="7"',timeout=60000);page.wait_for_timeout(2500)
  page.context.set_offline(True);page.route('**/*',lambda route:route.abort());page.locator('input[type=file][onchange="file_input_onload(this,load_type.disk,0)"]').set_input_files(str(assets/'sg24-gallery.dsk'));page.evaluate('(s)=>Module.ccall("wasm_queue_basic",null,["string"],[s])','RUN"TEST"\r');canvas=page.locator('canvas')
  def ram(address,length):return bytes(page.evaluate('([a,n])=>{Module.ccall("write_snapshot","number",["string"],["probe.ram"]);return Array.from(Module.FS.readFile("probe.ram").slice(a,a+n));}',[address,length]))
  def wait(index):
   wanted=(assets/meta['images'][index-1]['raw']).read_bytes();end=time.monotonic()+90
   while time.monotonic()<end:
    if ram(0xe00,6144)==wanted and ram(0x2606,1)==bytes([index]):canvas.screenshot(path=str(out/f'scene-{index:02d}.png'));return
    page.wait_for_timeout(200)
   canvas.screenshot(path=str(out/'failed.png'));raise AssertionError(('gallery browser framebuffer mismatch',index))
  def key(value):canvas.focus();page.keyboard.press(value,delay=150)
  wait(1);key('Space');wait(2);key('ArrowLeft');wait(1);key('ArrowLeft');wait(16);key('q')
  end=time.monotonic()+20
  while time.monotonic()<end:
   if ram(0x2606,1)==b'\0':break
   page.wait_for_timeout(100)
  else:raise AssertionError('gallery did not exit')
  canvas.screenshot(path=str(out/'basic.png'));browser.close()
 (out/'summary.json').write_text(json.dumps(dict(status='PASS',physical_browser_keyboard=True,next=True,previous=True,wrap=True,returned_to_basic=True,framebuffers_verified=[1,2,16],disk_sha256=hashlib.sha256((assets/'sg24-gallery.dsk').read_bytes()).hexdigest()),indent=2)+'\n');print(out/'summary.json')
if __name__=='__main__':main()
