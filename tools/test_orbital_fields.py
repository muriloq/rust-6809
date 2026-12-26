#!/usr/bin/env python3
"""Check every video field between Orbital Patrol page flips in raster-tracing XRoar."""

import argparse
import json
import os
from pathlib import Path
from orbital_artifact import disk_path, launch_name

from coco import CoCo
from ebdt_disk import disk_image, read_files
from smoke import symbols
from std_disk_gate import prepare, release
from test_orbital_opening import TRACE_FIELD, TRACE_RECORD
from test_orbital_patrol import Session, TITLE, WAVE, front, key


def fetched_page(field):
    assert field[::TRACE_RECORD] == bytes(range(192)), 'incomplete or misaligned VDG trace'
    return b''.join(field[end - 32:end] for end in range(TRACE_RECORD, TRACE_FIELD + 1, TRACE_RECORD))


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--xroar', type=Path, required=True,
                        help='XRoar built with patches/xroar-tiny-adventure-raster.patch')
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    trace = args.output.resolve() / 'raster.bin'
    os.environ['XROAR'] = str(args.xroar.resolve())
    os.environ['TINY_RASTER_TRACE'] = str(trace)

    image = disk_path(args.build).read_bytes()
    manifest = json.loads((args.build / 'manifest.json').read_text())
    has_cover = manifest.get('wobble_opening', False)
    if has_cover:
        files = read_files(image)
        files['TEST.BAS']['data'] = f'10 RUN "{launch_name(files)}"\r'.encode()
        image = disk_image([(name, entry['type'], entry['ascii'], entry['data'])
                            for name, entry in files.items()])
        intro = symbols(args.build / 'intro.map')
    disk = args.output / 'test.dsk'
    disk.write_bytes(prepare(image))
    labels = symbols(args.build / 'game/program.map')
    # Hold both movement directions in separate stretches during autofire.
    key_events = {8: (100, 1), 28: (100, 0), 32: (97, 1), 58: (97, 0)}
    field_count = 0
    with CoCo(disk, args.output / 'xroar.log', 'decb', pseudo_regs=True) as machine:
        remote = machine.remote
        remote.sock.settimeout(25)
        release(remote)
        if has_cover:
            for _ in range(30):
                remote.until(intro['orbital_opening_field'])
            key(remote, 32)
        remote.until(labels['_start'])
        # Only step() and pulse() are used here. Sprite widths are irrelevant.
        game = Session(remote, labels, 16)
        assert game.presented()[0] == TITLE
        if has_cover:
            key(remote, 32, 0)
            assert game.step()[0] == TITLE
        assert game.pulse(32)[0] == WAVE
        with trace.open('rb') as capture:
            # stdio may write the prefix of another field before its final scanline.
            already_read = capture.seek(0, 2)
            capture.seek(already_read - already_read % TRACE_FIELD)
            for update in range(75):
                if update in key_events:
                    key(remote, *key_events[update])
                page = front(remote)
                expected = remote.read(page, 6144)
                assert game.step()[0] == WAVE
                assert front(remote) != page, f'update {update}: the hardware page did not change'
                position = capture.tell()
                data = capture.read()
                complete = len(data) // TRACE_FIELD * TRACE_FIELD
                assert complete, f'update {update}: no complete video field'
                capture.seek(position + complete)
                for start in range(0, complete, TRACE_FIELD):
                    actual = fetched_page(data[start:start + TRACE_FIELD])
                    assert actual == expected, (
                        f'update {update}, field {start // TRACE_FIELD}: video fetched a different page '
                        f'from the visible buffer at ${page:04X}'
                    )
                    field_count += 1
    print(f'PASS: {field_count} complete video fields checked over 75 page flips')


if __name__ == '__main__':
    main()
