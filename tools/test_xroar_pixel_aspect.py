#!/usr/bin/env python3
"""Measure a stationary PMODE 4 reference circle with XRoar Online 60Hz Scaling on/off.

Requires Playwright/Chromium and Pillow. Uses real disk loading and UI controls;
never modifies emulated RAM. The display-option toggle must not alter VRAM.
"""
import argparse,hashlib,json,time
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
URL='https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos'
SQUARE_URL=URL+'&-no-vo-scale-60hz'
def components(width,height,dark):
 todo=set(dark);result=[]
 while todo:
  first=todo.pop();stack=[first];size=0;left=width;top=height;right=bottom=0;edge=False
  while stack:
   pos=stack.pop();x=pos%width;y=pos//width;size+=1;left=min(left,x);right=max(right,x);top=min(top,y);bottom=max(bottom,y);edge|=x in(0,width-1)or y in(0,height-1)
   for yy in range(max(0,y-1),min(height,y+2)):
    for xx in range(max(0,x-1),min(width,x+2)):
     at=yy*width+xx
     if at in todo:todo.remove(at);stack.append(at)
  if not edge:result.append(dict(pixels=size,bounds=[left,top,right,bottom],width=right-left+1,height=bottom-top+1))
 return result
def raster_circle(frame):
 assert len(frame)==6144
 dark=[i for i in range(256*192)if not frame[i//8]&(128>>(i%8))]
 result=max(components(256,192,dark),key=lambda c:c['pixels'])
 assert 150<=result['width']<=156 and result['width']==result['height'],result
 return result
def displayed_circle(path):
 image=Image.open(path).convert('RGB');w,h=image.size
 dark=[i for i,(r,g,b)in enumerate(image.getdata())if max(r,g,b)<115]
 candidates=[c for c in components(w,h,dark)if c['width']>w*.3 and c['height']>h*.3]
 assert candidates,'reference circle absent from screenshot'
 return max(candidates,key=lambda c:c['pixels'])
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--disk',type=Path,default=ROOT/'build/rust-coco-circle-fonts.dsk');p.add_argument('--output',type=Path,default=ROOT/'build/xroar-pixel-aspect');a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);disk=a.disk.resolve()
 with sync_playwright()as pw:
  browser=pw.chromium.launch(headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1400,'height':1100});page.goto(URL,wait_until='domcontentloaded',timeout=60000)
  page.wait_for_function('typeof Module!=="undefined" && typeof Module.FS!=="undefined" && document.querySelector("#machine").options.length>1',timeout=60000);page.wait_for_timeout(2500)
  control=page.locator('#ntsc_scaling');label=control.evaluate('(el)=>el.parentElement.textContent.trim()');assert control.is_checked(),'default scaling changed'
  page.locator('input[type=file][onchange="file_input_onload(this,load_type.disk,0)"]').set_input_files(str(disk));page.evaluate('(s)=>Module.ccall("wasm_queue_basic",null,["string"],[s])','RUN"DEMO"\r')
  def ram():return bytes(page.evaluate('()=>{Module.ccall("write_snapshot","number",["string"],["aspect.ram"]);return Array.from(Module.FS.readFile("aspect.ram").slice(0xe00,0x2600));}'))
  end=time.monotonic()+40;frame=b''
  while time.monotonic()<end:
   frame=ram()
   try:native=raster_circle(frame);break
   except(AssertionError,ValueError):page.wait_for_timeout(300)
  else:raise AssertionError('static reference demo did not draw its circle')
  page.wait_for_timeout(400);canvas=page.locator('canvas');canvas.screenshot(path=str(out/'60hz-scaling-on.png'));before=ram();on=displayed_circle(out/'60hz-scaling-on.png')
  control.evaluate('(el)=>el.click()');page.wait_for_timeout(500);assert not control.is_checked();canvas.screenshot(path=str(out/'60hz-scaling-off.png'));after=ram();off=displayed_circle(out/'60hz-scaling-off.png')
  assert before==after,'UI option changed guest pixels';assert abs(on['height']/on['width']-1.2)<.035,on;assert abs(off['height']/off['width']-1)<.025,off
  # The reproducible link must also disable scaling on initial page load.
  page.goto(SQUARE_URL,wait_until='domcontentloaded',timeout=60000);page.wait_for_function('typeof Module!=="undefined" && document.querySelector("#machine").options.length>1',timeout=60000);page.wait_for_timeout(1000);assert not page.locator('#ntsc_scaling').is_checked()
  report=dict(status='PASS',default_url=URL,square_pixel_url=SQUARE_URL,reference_disk=str(disk),disk_sha256=hashlib.sha256(disk.read_bytes()).hexdigest(),native_circle=native,scaled_circle=on,square_circle=off,vram_unchanged=True,ui_label=label);(out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2));browser.close()
if __name__=='__main__':main()
