#!/usr/bin/env python3
"""Boot the shipped Brickstorm disk through the offline browser launcher.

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
    return Array.from(Module.FS.readFile('brickstorm.ram'));
}"""


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'build/brickstorm')
    parser.add_argument('--chromium', type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    web = out/'browser'
    disk = out/'brstorm.dsk'
    assert disk.read_bytes() == (web/'brstorm.dsk').read_bytes()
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
            '--no-sandbox', '--disable-dev-shm-usage', '--enable-unsafe-swiftshader',
            '--autoplay-policy=no-user-gesture-required'])
        page = browser.new_page(viewport={'width': 1200, 'height': 1000}, service_workers='block')
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.route('**/*', serve_local)
        page.goto('http://127.0.0.1/index.html')
        page.get_by_role('link', name='Open XRoar').click()
        page.wait_for_function("typeof Module !== 'undefined' && Module.FS && "
                               "document.querySelector('#machine').options.length > 1")
        assert not errors, errors
        canvas = page.locator('#canvas')
        canvas.click()
        # BASIC is ready before submitting the manual disk startup command.
        page.wait_for_function(f"() => String.fromCharCode(...({SNAPSHOT})().slice(0x400, 0x600))"
                               ".includes('OK')", polling=200, timeout=15000)
        ram = page.evaluate(SNAPSHOT)
        assert len(ram) == 65536, f'Expected 64 KB RAM, got {len(ram)} bytes'
        page.locator('input[onchange="file_input_onload(this,load_type.disk,0)"]').set_input_files(disk)
        page.wait_for_function("document.querySelector('#disk0').textContent.includes('brstorm.dsk')")
        page.evaluate('(command) => queue_basic(command)', 'RUN"BRSTORM"\r')
        page.wait_for_function(f"""() => {{
            const ram = ({SNAPSHOT})();
            return [1, 2, 4].includes(ram[0x4c8f]) &&
                ram.slice(0xe00, 0x3e00).every(byte => byte >= 128);
        }}""", polling=200, timeout=60000)
        print('Browser entered game with both SG24 pages initialized', flush=True)
        page.wait_for_timeout(2500)
        ram = page.evaluate(SNAPSHOT)
        for base in (0xe00, 0x2600):
            for row in range(8):
                left = bool(ram[base+(166+row)*32+15] & 4)
                right = bool(ram[base+(166+row)*32+16] & 8)
                assert (left, right) == (True, True), (base, row, left, right)
        canvas.screenshot(path=out/'browser-ready.png')
        ready = ram[0xe00:0x3e00]
        canvas.focus()
        page.keyboard.press('Space', delay=150)
        # The complete launch phrase plays before the first ball movement.
        page.wait_for_function(f"""() => {{
            const ram = ({SNAPSHOT})();
            return [0xe00, 0x2600].every(base =>
                !(ram[base+166*32+15] & 4) && !(ram[base+166*32+16] & 8));
        }}""", polling=200, timeout=10000)
        assert page.evaluate(SNAPSHOT)[0xe00:0x3e00] != ready, 'Space did not serve the ball'
        canvas.screenshot(path=out/'browser-playing.png')
        page.keyboard.press('q', delay=400)
        try:
            page.wait_for_function(f"() => ({SNAPSHOT})()[0x3e10] === 66", polling=200, timeout=10000)
        except Exception:
            canvas.screenshot(path=out/'browser-return-failure.png')
            state = bytes(page.evaluate(SNAPSHOT))
            (out/'browser-return-failure.ram').write_bytes(state)
            print('Return failure', state[0x3e00:0x3e30].hex(), state[0x4c8f],
                  state[0x400:0x600], flush=True)
            raise
        assert not errors, errors
        canvas.screenshot(path=out/'browser-basic.png')
        browser.close()

    report = dict(integration='PASS', disk_sha256=hashlib.sha256(disk.read_bytes()).hexdigest(),
                  ram_bytes=65536, launcher='PASS', javascript_errors=errors,
                  ready_ball_geometry='PASS', keyboard_serve='PASS', basic_return='PASS')
    (out/'browser-verification.json').write_text(json.dumps(report, indent=2)+'\n')
    for name in ('verification.json', 'manifest.json'):
        path = out/name
        if path.exists():
            record = json.loads(path.read_text())
            record.get('verification', record)['browser'] = 'PASS'
            path.write_text(json.dumps(record, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
