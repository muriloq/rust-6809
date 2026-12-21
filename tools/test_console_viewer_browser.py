#!/usr/bin/env python3
"""Verify physical Shift+Arrow events with the local EBDT browser emulator."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import TimeoutError as BrowserTimeout, sync_playwright

from console_window_oracle import View, geometry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--disk', type=Path, required=True)
    parser.add_argument('--emulator', type=Path, required=True,
                        help='EBDT web-emulators directory containing coco/xroar-wasm.html')
    parser.add_argument('--chromium', type=Path, help='optional existing Chromium executable')
    parser.add_argument('--screenshot', type=Path, help='save the canvas if the test fails')
    parser.add_argument('--option', type=int, choices=[3,7], default=3)
    args = parser.parse_args()
    disk, emulator = args.disk.resolve(), args.emulator.resolve()
    url = 'http://127.0.0.1/coco/xroar-wasm.html?machine=cocous&cart=rsdos&-ram=64&-kbd-bind=Tab%3Dpre%3Aclear'

    def serve_local(route):
        request = urlsplit(route.request.url)
        path = (emulator / request.path.lstrip('/')).resolve()
        if request.hostname != '127.0.0.1' or not path.is_relative_to(emulator) or not path.is_file():
            route.abort()
            return
        media_type = 'application/wasm' if path.suffix == '.wasm' else None
        route.fulfill(path=path, content_type=media_type)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=args.chromium, args=[
            '--no-sandbox', '--disable-dev-shm-usage', '--enable-unsafe-swiftshader'])
        page = browser.new_page(viewport={'width': 1400, 'height': 1100}, service_workers='block')
        page.route('**/*', serve_local)
        page.goto(url, wait_until='domcontentloaded')
        page.wait_for_function('typeof Module !== "undefined" && Module.FS && '
                               'document.querySelector("#machine").value === "7"')
        page.locator('input[onchange="file_input_onload(this,load_type.disk,0)"]').set_input_files(disk)
        page.wait_for_function("document.querySelector('#disk0').textContent.includes('.dsk')")
        canvas = page.locator('canvas')
        canvas.focus()
        page.evaluate('(command) => queue_basic(command)', 'RUN"DEMO"\r')
        menu_ready = """() => {
            Module.ccall("write_snapshot", "number", ["string"], ["console-probe.ram"]);
            return Module.FS.readFile("console-probe.ram")[0x64f6] === 0x5a;
        }"""
        try:
            page.wait_for_function(menu_ready, polling=150, timeout=15000)
        except BrowserTimeout:
            if args.screenshot:
                canvas.screenshot(path=args.screenshot)
            raise
        page.wait_for_timeout(500)
        page.evaluate('(option) => queue_basic(option)', f'{args.option}\r')

        # Read the console diagnostic block from a snapshot without injecting
        # guest input or modifying guest RAM.
        read_console = """() => {
            Module.ccall("write_snapshot", "number", ["string"], ["console-probe.ram"]);
            return Array.from(Module.FS.readFile("console-probe.ram").slice(0x4c00, 0x4c17));
        }"""
        view = View(geometry('pmode3',4,32) if args.option==7 else geometry('pmode4',6,40))
        observed = []

        def check(key, timeout=15000):
            expected = [int(view.wrap), view.x, view.y >> 8, view.y & 255]
            focus = [int(view.focused), view.outer_x, view.outer_y, int(view.outer_wrap)]
            predicate = f"""expected => {{
                const info = ({read_console})();
                return info.slice(0, 6).join() === '86,73,69,87,{view.g["columns"]},{view.g["rows"]}' &&
                       expected.every((byte, i) => byte === info[10 + i]) &&
                       info.slice(19, 23).join() === "{','.join(map(str, focus))}";
            }}"""
            try:
                page.wait_for_function(predicate, arg=expected, polling=50, timeout=timeout)
            except BrowserTimeout as error:
                if args.screenshot:
                    canvas.screenshot(path=args.screenshot)
                actual = bytes(page.evaluate(read_console)).hex()
                raise AssertionError(f'{key}: expected wrap/x/y {expected}, diagnostics {actual}') from error
            observed.append(dict(key=key, wrap=view.wrap, x=view.x, y=view.y, focused=view.focused,
                                 outer_x=view.outer_x, outer_y=view.outer_y, outer_wrap=view.outer_wrap))

        check('initial', timeout=45000)
        for key, code in [
            ('ArrowRight', 9), ('Shift+ArrowRight', 93), ('Shift+ArrowLeft', 21),
            ('Tab', 12), ('w', 87), ('ArrowRight', 9), ('ArrowDown', 10), ('Tab', 12),
            ('w', 87), ('Shift+ArrowDown', 91), ('Shift+ArrowUp', 95),
        ]:
            modifier, _, direction = key.rpartition('+')
            if modifier:
                page.keyboard.down(modifier)
            page.keyboard.down(direction)
            try:
                view.key(code)
                check(key)
            finally:
                page.keyboard.up(direction)
                if modifier:
                    page.keyboard.up(modifier)
            # Allow a neutral keyboard scan before the next physical press.
            page.wait_for_timeout(100)
        browser.close()

    print(json.dumps(observed, indent=2))


if __name__ == '__main__':
    main()
