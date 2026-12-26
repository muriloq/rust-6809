#!/usr/bin/env python3
"""Check Orbital Patrol's right gutter on the local XRoar Online canvas."""

import argparse
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image
from playwright.sync_api import sync_playwright

from ebdt_disk import read_files
from orbital_artifact import launch_name

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--disk', type=Path, required=True)
    parser.add_argument('--emulator', type=Path, default=ROOT.parent/'ebdt/web-emulators')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--chromium', type=Path, help='use an existing Chromium executable')
    args = parser.parse_args()
    root = args.emulator.resolve()
    args.output.mkdir(parents=True, exist_ok=False)
    files = read_files(args.disk.read_bytes())
    bitmap = files['OPENING.BIN']['data'][5:-5]
    url = ('http://127.0.0.1/coco/xroar-wasm.html?machine=cocous&cart=rsdos'
           '&-ram=64&-tv-input=cmp-rb&-ccr=simple&-no-vo-scale-60hz')

    def serve_local(route):
        request = urlsplit(route.request.url)
        path = (root / request.path.lstrip('/')).resolve()
        if request.hostname != '127.0.0.1' or not path.is_relative_to(root) or not path.is_file():
            route.abort()
        else:
            route.fulfill(path=path, content_type='application/wasm' if path.suffix == '.wasm' else None)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=args.chromium, args=[
            '--no-sandbox', '--disable-dev-shm-usage', '--enable-unsafe-swiftshader'])
        page = browser.new_page(viewport={'width': 1400, 'height': 1100}, service_workers='block')
        page.route('**/*', serve_local)
        page.goto(url, wait_until='domcontentloaded')
        page.wait_for_function('typeof Module !== "undefined" && Module.FS && '
                               'document.querySelector("#machine").value === "7"')
        page.locator('input[onchange="file_input_onload(this,load_type.disk,0)"]').set_input_files(args.disk.resolve())
        page.wait_for_function("document.querySelector('#disk0').textContent.includes('.dsk')")
        canvas = page.locator('canvas')
        canvas.evaluate('(canvas) => Object.assign(canvas.style, {width:"640px",height:"480px"})')
        canvas.focus()
        page.evaluate('(command) => queue_basic(command)', f'RUN"{launch_name(files)}"\r')
        page.wait_for_function("""expected => {
            Module.ccall("write_snapshot", "number", ["string"], ["patrol-probe.ram"]);
            const ram = Module.FS.readFile("patrol-probe.ram");
            return expected.every((byte, i) => ram[0x0fe0 + i] === byte)
                && ram.slice(0x0e00, 0x1000).every(byte => byte === 0x80);
        }""", arg=list(bitmap), polling=200, timeout=60000)

        page.wait_for_timeout(500)
        for index in range(4):
            page.wait_for_timeout(160 + index*13)
            path = args.output / f'composite-{index}.png'
            canvas.screenshot(path=path)
            with Image.open(path) as image:
                image = image.convert('RGB')
                assert image.size == (640, 480)
                # At 2x NTSC scale the active image starts at (64,48).
                # Skip the filter support at the edge of the last glyph.
                footer = image.crop((104, 342, 536, 427))
                gutter = image.crop((550, 342, 594, 430))
                assert max(high for _, high in footer.getextrema()) > 128, 'footer missing'
                assert max(high for _, high in gutter.getextrema()) <= 8, ('colored gutter', path)
        browser.close()
    print('PASS, composite right gutter black in four captures')


if __name__ == '__main__':
    main()
