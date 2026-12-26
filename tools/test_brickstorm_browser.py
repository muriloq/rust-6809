#!/usr/bin/env python3
"""Check insertion and boot of the shipped Brickstorm disk in browser XRoar.

Requires Playwright and an installed Chromium (or --chromium PATH).
"""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = """() => {
    Module.ccall('write_snapshot', 'number', ['string'], ['brickstorm.ram']);
    if (!Module.FS.analyzePath('brickstorm.ram').exists) return [];
    return Array.from(Module.FS.readFile('brickstorm.ram'));
}"""


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'build/brickstorm')
    parser.add_argument('--chromium', type=Path)
    parser.add_argument('--joystick',action='store_true',help='exercise browser right-joystick axis and fire instead of Space')
    parser.add_argument('--url', help='test an existing XRoar page instead of the offline launcher')
    args = parser.parse_args()
    out = args.output.resolve()
    web = out/'browser'
    disk = out/'brstorm.dsk'
    disk_bytes = disk.read_bytes()
    assert disk_bytes == (web/'brstorm.dsk').read_bytes()
    prefix = 'browser-online' if args.url else 'browser'
    errors = []

    def serve_local(route):
        request = urlsplit(route.request.url)
        path = (web/request.path.lstrip('/')).resolve()
        if request.hostname != '127.0.0.1' or not path.is_relative_to(web) or not path.is_file():
            route.abort()
        else:
            route.fulfill(path=path, content_type='application/wasm' if path.suffix == '.wasm' else None)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=args.chromium, args=[
            '--no-sandbox', '--disable-dev-shm-usage', '--enable-unsafe-swiftshader'])
        page = browser.new_page(viewport={'width': 1200, 'height': 1000}, service_workers='block')
        page.on('pageerror', lambda error: errors.append(str(error)))
        if args.url:
            page.goto(args.url, wait_until='domcontentloaded', timeout=60000)
        else:
            page.route('**/*', serve_local)
            page.goto('http://127.0.0.1/index.html')
            page.get_by_role('link', name='Open XRoar').click()
        page.wait_for_function("typeof Module !== 'undefined' && Module.FS && "
                               "document.querySelector('#machine').options.length > 1")
        assert not errors, errors
        canvas = page.locator('#canvas')
        # BASIC is ready before submitting the manual disk startup command.
        page.wait_for_function(f"() => String.fromCharCode(...({SNAPSHOT})().slice(0x400, 0x600))"
                               ".includes('OK')", polling=200, timeout=15000)
        ram = page.evaluate(SNAPSHOT)
        assert len(ram) == 65536, f'Expected 64 KB RAM, got {len(ram)} bytes'
        page.locator('input[onchange="file_input_onload(this,load_type.disk,0)"]').set_input_files(disk)
        page.wait_for_function("document.querySelector('#disk0').textContent.includes('brstorm.dsk')")
        inserted = page.evaluate(SNAPSHOT)
        timer = int.from_bytes(bytes(inserted[0x112:0x114]), 'big')
        # Check insertion on its own before submitting any BASIC commands.
        page.wait_for_function(f"""before => {{
            const ram = ({SNAPSHOT})();
            const elapsed = ((ram[0x112]*256+ram[0x113])-before) & 65535;
            return elapsed >= 15 && elapsed < 60000;
        }}""", arg=timer, polling=200, timeout=10000)
        queue = '(command) => Module.ccall("wasm_queue_basic", null, ["string"], [command])'
        page.evaluate(queue, 'DIR\r')
        page.wait_for_function(f"() => String.fromCharCode(...({SNAPSHOT})().slice(0x400, 0x600))"
                               ".includes('BRSTORM')", polling=200, timeout=10000)
        assert not errors, errors
        print('Disk insertion keeps the CoCo clock and DIR responsive', flush=True)
        page.evaluate(queue, 'RUN"BRSTORM"\r')
        bitmap=list((ROOT/'examples/brickstorm/generated/opening.bin').read_bytes())
        page.wait_for_function(f"""image => {{const ram=({SNAPSHOT})();
            return ram[0x4c8e]>=4 && image.every((value,i)=>ram[0xfe0+i]===value);}}""",arg=bitmap,timeout=60000)
        canvas.screenshot(path=out/f'{prefix}-opening.png')
        canvas.focus()
        def fire():
            page.evaluate('wasm_js_set_button(0,1)')
            page.wait_for_timeout(400)
            page.evaluate('wasm_js_set_button(0,0)')
        if args.joystick: fire()
        else: page.keyboard.press('Space',delay=500)
        page.wait_for_function(f"""() => {{
            const ram = ({SNAPSHOT})();
            return [1, 2, 4].includes(ram[0x4c8f]) &&
                ram.slice(0xe00, 0x3e00).every(byte => byte >= 128);
        }}""", polling=200, timeout=60000)
        print('Browser entered game with both SG24 pages initialized', flush=True)
        # Wait for READY rather than a fixed delay. R begins 110, S (STAGE)
        # begins 011, so both pages must show the first pixel and omit the third.
        page.wait_for_function(f"""() => {{
            const ram = ({SNAPSHOT})();
            return [0xe00, 0x2600].every(base =>
                (ram[base+132*32+11] & 8) && !(ram[base+132*32+12] & 8));
        }}""", polling=200, timeout=10000)
        ram = page.evaluate(SNAPSHOT)
        for base in (0xe00, 0x2600):
            for row in range(10):
                for column in range(4):
                    byte = ram[base+(161+row)*32+15+column//2]
                    on = bool(byte & (8 if column%2 == 0 else 4))
                    expected = row not in (0,9) or column in (1,2)
                    assert on == expected, (base, row, column, on, expected)
                    if on:
                        assert (byte >> 4) & 7 == 4, (row, column, byte)
        for base in (0xe00, 0x2600):
            for x,y,color in [(112,175,7),(112,180,5),(112,177,4),(104,180,5),(148,180,5),(120,175,4),(116,180,None),(136,180,None),(120,178,4),(124,178,None),(120,179,None),(124,179,4)]:
                byte=ram[base+y*32+x//8]
                actual=(byte>>4)&7 if byte&(8 if x%8==0 else 4) else None
                assert actual==color,(base,x,y,actual,color)
        for base in (0xe00, 0x2600):
            for y in range(174,187):
                for column in range(12):
                    colors=[]
                    for x in (104+column*4,148-column*4):
                        byte=ram[base+y*32+x//8]
                        colors.append((byte>>4)&7 if byte&(8 if x%8==0 else 4) else None)
                    assert colors[0]==colors[1],(base,y,column,colors)
        canvas.screenshot(path=out/f'{prefix}-ready.png')
        ready = ram[0xe00:0x3e00]
        canvas.focus()
        if args.joystick: fire()
        else: page.keyboard.press('Space', delay=400)
        # The complete launch phrase plays before the first ball movement.
        page.wait_for_function(f"""() => {{
            const ram = ({SNAPSHOT})();
            return [0xe00, 0x2600].every(base =>
                !(ram[base+161*32+15] & 4) && !(ram[base+161*32+16] & 8));
        }}""", polling=200, timeout=20000)
        assert page.evaluate(SNAPSHOT)[0xe00:0x3e00] != ready, 'Space did not serve the ball'
        if args.joystick:
            # The first fire activates analog input. Let that served ball finish,
            # then test neutral/movement while attached: losing a life resets
            # the paddle to center and would otherwise resemble joystick drift.
            page.wait_for_function(f"""() => {{
                const ram = ({SNAPSHOT})();
                return [0xe00, 0x2600].every(base =>
                    (ram[base+132*32+11] & 8) && !(ram[base+132*32+12] & 8));
            }}""", polling=200, timeout=60000)
            def paddle_center(require_same=False):
                # A snapshot may catch the back page between dirty restore
                # and sprite drawing. Retry until both complete poses exist.
                for attempt in range(12):
                    state=page.evaluate(SNAPSHOT);centers=[]
                    for base in (0xe00,0x2600):
                        tips=[x for x in range(8,248,4) if
                              (state[base+180*32+x//8]>>4)&7==5 and
                              state[base+180*32+x//8]&(8 if x%8==0 else 4)]
                        if len(tips)==6: centers.append((tips[0]+tips[-1]+4)//2)
                    if len(centers)==2 and (not require_same or centers[0]==centers[1]): return sum(centers)//2
                    page.wait_for_timeout(30)
                (out/f'{prefix}-joystick-failure.ram').write_bytes(bytes(state))
                canvas.screenshot(path=out/f'{prefix}-joystick-failure.png')
                raise AssertionError('No complete paddle poses in browser pages')
            before=paddle_center()
            page.evaluate('wasm_js_set_axis(0,0)')
            page.wait_for_timeout(700)
            page.evaluate('wasm_js_set_axis(0,32767)')
            page.wait_for_timeout(500)
            left=paddle_center(True);assert left<before,(before,left)
            page.wait_for_timeout(200)
            assert paddle_center(True)==left,'Centered browser joystick drifts'
            page.evaluate('wasm_js_set_axis(0,65535)')
            page.wait_for_timeout(700)
            page.evaluate('wasm_js_set_axis(0,32767)')
            page.wait_for_timeout(500)
            assert paddle_center(True)>left,'Browser joystick does not move right'
        canvas.screenshot(path=out/f'{prefix}-playing.png')
        page.keyboard.press('q', delay=400)
        try:
            page.wait_for_function(f"() => ({SNAPSHOT})()[0x3e10] === 66", polling=200, timeout=10000)
        except Exception:
            canvas.screenshot(path=out/f'{prefix}-return-failure.png')
            state = bytes(page.evaluate(SNAPSHOT))
            (out/f'{prefix}-return-failure.ram').write_bytes(state)
            print('Return failure', state[0x3e00:0x3e30].hex(), state[0x4c8f],
                  state[0x400:0x600], flush=True)
            raise
        assert not errors, errors
        canvas.screenshot(path=out/f'{prefix}-basic.png')
        tested_url = page.url
        browser.close()

    assert disk.read_bytes() == disk_bytes, 'Disk changed during the browser test'
    report = dict(integration='PASS', disk_sha256=hashlib.sha256(disk_bytes).hexdigest(),
                  url=tested_url, insertion_clock='PASS', basic_dir='PASS',
                  ram_bytes=65536, launcher='PASS', javascript_errors=errors,
                  ready_ball_geometry='PASS', paddle_reference_palette='PASS', paddle_color_symmetry='PASS', opening_wobble_bitmap='PASS', input=('right-joystick' if args.joystick else 'keyboard'), joystick_motion=('PASS' if args.joystick else 'UNTESTED'), serve='PASS', basic_return='PASS')
    (out/f'{prefix}-verification.json').write_text(json.dumps(report, indent=2)+'\n')
    for name in ('verification.json', 'manifest.json'):
        path = out/name
        if path.exists():
            record = json.loads(path.read_text())
            record.get('verification', record)['browser_online' if args.url else 'browser'] = 'PASS'
            path.write_text(json.dumps(record, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
