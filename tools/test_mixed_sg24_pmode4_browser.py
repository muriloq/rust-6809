#!/usr/bin/env python3
"""Observe actual mixed raster output, not merely its framebuffer, in XRoar Online."""
import argparse,json,time,hashlib
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright

def verify_capture(path,raw,artifact_text=False):
 im=Image.open(path).convert('RGB');assert im.size==(640,480),'unexpected browser canvas scale'
 # Default CoCo US canvas: 256x192 active pixels at 2x, origin (64,48).
 # Check one center sample for EVERY SG24 pixel, then EVERY PMODE4 pixel.
 for y in range(144):
  for x in range(64):
   b=raw[y*32+x//2];bit=(8 if x%2==0 else 4)if y%12<6 else(2 if x%2==0 else 1)
   actual=max(im.getpixel((64+x*8+4,48+y*2+1)))>70
   assert actual==bool(b&bit),('actual SG24 raster mismatch',x,y)
 for y in range(144,192):
  for x in range(256):
   rgb=im.getpixel((64+x*2+1,48+y*2+1));on=bool(raw[y*32+x//8]&(128>>(x&7)))
   if artifact_text:
    # CSS1 white-on-black retains NTSC cross-colour fringes in this decoder.
    # Every lit pixel must remain lit; dark pixels beyond the two-pixel
    # horizontal filter support must be exactly black. Ignore overscan edges.
    if 4<=x<252:
     if on:assert max(rgb)>240,('PMODE4 lit pixel missing',x,y)
     elif not any(raw[y*32+i//8]&(128>>(i&7))for i in range(max(0,x-2),min(256,x+3))):
      assert rgb==(0,0,0),('PMODE4 background not black',x,y,rgb)
   else:
    assert (rgb[1]>100)==on,('actual PMODE4 raster mismatch',x,y)
 return dict(split_line=144,sg24_pixels=64*144,pmode4_pixels=256*48)

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--reference',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);wanted=a.reference.read_bytes();disk=a.build/'test.dsk';url='https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos&-no-vo-scale-60hz'
 with sync_playwright()as p:
  browser=p.chromium.launch(headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1400,'height':1100});page.goto(url,wait_until='domcontentloaded',timeout=60000);page.wait_for_function('typeof Module!=="undefined" && typeof Module.FS!=="undefined" && document.querySelector("#machine").value=="7"',timeout=60000);page.wait_for_timeout(2500)
  page.context.set_offline(True);page.route('**/*',lambda route:route.abort());page.locator('input[type=file][onchange="file_input_onload(this,load_type.disk,0)"]').set_input_files(str(disk.resolve()));page.evaluate('(s)=>Module.ccall("wasm_queue_basic",null,["string"],[s])','RUN"TEST"\r');canvas=page.locator('canvas')
  def ram(address,length):return bytes(page.evaluate('([a,n])=>{Module.ccall("write_snapshot","number",["string"],["probe.ram"]);return Array.from(Module.FS.readFile("probe.ram").slice(a,a+n));}',[address,length]))
  end=time.monotonic()+90
  while time.monotonic()<end:
   if ram(0xe00,6144)==wanted and int.from_bytes(ram(0x2602,2),'big')>=8:break
   page.wait_for_timeout(200)
  else:canvas.screenshot(path=str(out/'failed.png'));raise AssertionError('raster prototype not ready')
  captures=[]
  for index in range(3):
   page.wait_for_timeout(350);frame=out/f'mixed-{index}.png';canvas.screenshot(path=str(frame));verify_capture(frame,wanted);captures.append(str(frame.name))
  canvas.focus();page.keyboard.press('q',delay=150);end=time.monotonic()+15
  while time.monotonic()<end:
   if ram(0x3e10,1)==b'B' and ram(0x2600,1)==b'\3':break
   page.wait_for_timeout(100)
  else:raise AssertionError('Q did not return to BASIC')
  canvas.screenshot(path=str(out/'basic.png'));browser.close()
 (out/'summary.json').write_text(json.dumps(dict(status='PASS',actual_raster_verified=True,split_line=144,sg24_pixel_samples_per_capture=9216,pmode4_pixel_samples_per_capture=12288,disk_sha256=hashlib.sha256(disk.read_bytes()).hexdigest(),framebuffer_exact=True,physical_q=True,returned_to_basic=True,captures=captures),indent=2)+'\n');print(out/'summary.json')
if __name__=='__main__':main()
