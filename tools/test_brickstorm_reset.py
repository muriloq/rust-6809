#!/usr/bin/env python3
"""Exercise XRoar's actual Soft Reset button and execute BASIC afterward."""
import argparse
import hashlib
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
from test_brickstorm_browser import SNAPSHOT,ROOT


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--disk',type=Path,default=ROOT/'build/brickstorm/brstorm.dsk')
    parser.add_argument('--output',type=Path,default=ROOT/'build/brickstorm/reset-verification.json')
    parser.add_argument('--chromium',type=Path,default=Path('/usr/bin/microsoft-edge'))
    args=parser.parse_args();raw=args.disk.read_bytes();report={'disk_sha256':hashlib.sha256(raw).hexdigest(),'stages':{}}
    with sync_playwright()as playwright:
        browser=playwright.chromium.launch(headless=True,executable_path=str(args.chromium),args=['--no-sandbox','--disable-dev-shm-usage','--enable-unsafe-swiftshader'])
        page=browser.new_page();page.goto('https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos',wait_until='domcontentloaded')
        page.wait_for_function("typeof Module!=='undefined'&&Module.FS&&document.querySelector('#machine').options.length>1")
        page.wait_for_function(f"() => String.fromCharCode(...({SNAPSHOT})().slice(0x400,0x600)).includes('OK')",timeout=15000)
        page.locator('input[onchange="file_input_onload(this,load_type.disk,0)"]').set_input_files(args.disk)
        queue='command => Module.ccall("wasm_queue_basic",null,["string"],[command])'
        for stage in ['opening','playing','launch_sound']:
            page.evaluate(queue,'POKE &H4C60,0:POKE &H4C8E,0:POKE &H4C8F,0\r')
            page.wait_for_function(f"() => {{const ram=({SNAPSHOT})();return ram[0x4c60]===0&&ram[0x4c8e]===0&&ram[0x4c8f]===0;}}",polling=100,timeout=10000)
            page.evaluate(queue,'RUN"BRSTORM"\r')
            page.wait_for_function(f"() => ({SNAPSHOT})()[0x4c8e]>=4",polling=200,timeout=60000)
            if stage in ('playing','launch_sound'):
                page.locator('#canvas').focus();page.keyboard.press('Space',delay=500)
                page.wait_for_function(f"() => [1,2,4].includes(({SNAPSHOT})()[0x4c8f])",polling=200,timeout=60000)
                page.wait_for_function(f"() => {{const ram=({SNAPSHOT})();return [0xe00,0x2600].every(base=>(ram[base+132*32+11]&8)&&!(ram[base+132*32+12]&8));}}",polling=200,timeout=10000)
                page.keyboard.press('Space',delay=400);page.wait_for_timeout(8500 if stage=='playing' else 300)
            page.evaluate('wasm_soft_reset()')
            page.wait_for_timeout(300)
            page.evaluate(queue,'POKE &H4C60,165:PRINT 12345\r')
            try:
                page.wait_for_function(f"() => ({SNAPSHOT})()[0x4c60]===165",polling=200,timeout=12000)
                before=page.evaluate(SNAPSHOT);timer=before[0x112]*256+before[0x113]
                page.wait_for_function(f"before => {{const ram=({SNAPSHOT})();const d=((ram[0x112]*256+ram[0x113])-before)&65535;return d>=5&&d<60000;}}",arg=timer,polling=200,timeout=6000)
                page.evaluate(queue,'DIR\r')
                page.wait_for_function(f"() => String.fromCharCode(...({SNAPSHOT})().slice(0x400,0x600)).includes('BRSTORM')",polling=200,timeout=10000)
                report['stages'][stage]='PASS'
                args.output.write_text(json.dumps(report,indent=2)+'\n')
                print(stage,'soft reset returns to responsive BASIC',flush=True)
            except Exception:
                report['stages'][stage]='FAIL';page.locator('#canvas').screenshot(path=str(args.output.with_suffix('.png')))
                args.output.with_suffix('.ram').write_bytes(bytes(page.evaluate(SNAPSHOT)))
                report['integration']='FAIL';args.output.write_text(json.dumps(report,indent=2)+'\n');raise
        browser.close()
    report['integration']='PASS';args.output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
