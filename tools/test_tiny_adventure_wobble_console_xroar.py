#!/usr/bin/env python3
"""Exercise the Wobblemode/PMODE4 game in XRoar and verify the contiguous video region."""
import argparse
import csv
import io
import textwrap
import json
import os
import sys
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from coco import CoCo  # noqa: E402
from smoke import symbols  # noqa: E402
from std_disk_gate import prepare, release  # noqa: E402
from bench_measure import monitor, ticks  # noqa: E402
from ebdt_disk import disk_image, read_files  # noqa: E402
from build_goblin_disk2_fixture import BOOT_MARKER, BOOT_MARKER_ADDRESS  # noqa: E402

def scenes_from_csv(data):
 result={};current=None
 for number,row in enumerate(csv.reader(io.StringIO(data.decode('utf8')),delimiter=';'),1):
  if row[0].strip()=='SITUATION':
   current=row[1].strip();result[current]=dict(image=number,text=row[2].strip(),options=[])
  elif row[0].strip()=='OPTION':result[current]['options'].append((row[1].strip(),row[2].strip()))
 return result

def text_rows(lines):
 result=[]
 for line in lines:result.extend(textwrap.wrap(' '.join(line.split()),40,break_on_hyphens=False)or[''])
 return result

def expected_footer(font,lines,top):
 rows=text_rows(lines);top=min(top,max(0,len(rows)-4));out=bytearray(1536)
 for line,text in enumerate(rows[top:top+4]):
  for column,char in enumerate(text):
   for y,bits in enumerate(font[(ord(char)-32)*7:(ord(char)-31)*7]):
    for x in range(5):
     if bits&(128>>x):px=8+column*6+x;py=4+line*10+y;out[py*32+px//8]|=128>>(px&7)
 return bytes(out)



TRACE_LEFT = 120
TRACE_RIGHT = 112
TRACE_RECORD_BYTES = 1 + TRACE_LEFT + 512 + TRACE_RIGHT + 32
TRACE_FIELD_BYTES = 192 * TRACE_RECORD_BYTES


def check_raster(trace, crop, footer, *, since=None, previous=None, scene_first=0):
    """Check completed VDG fields, optionally including a viewport change."""
    with trace.open("rb") as stream:
        completed_fields = stream.seek(0, os.SEEK_END) // TRACE_FIELD_BYTES
        assert completed_fields >= 2
        first = completed_fields - 2 if since is None else since
        stream.seek(first * TRACE_FIELD_BYTES)
        fields = stream.read((completed_fields - first) * TRACE_FIELD_BYTES)
    phases = set()
    published = False
    for offset in range(0, len(fields), TRACE_FIELD_BYTES):
        field = fields[offset:offset + TRACE_FIELD_BYTES]
        assert field[::TRACE_RECORD_BYTES] == bytes(range(192))
        for phase in (0, 1):
            if all(
                field[(row + 1) * TRACE_RECORD_BYTES - 32:(row + 1) * TRACE_RECORD_BYTES]
                == crop[(row + phase) * 32:(row + phase + 1) * 32]
                for row in range(scene_first, 144 - phase)
            ):
                phases.add(phase)
                break
        else:
            raise AssertionError("displayed scene did not match either Wobblemode phase")
        actual_footer = bytearray()
        for y in range(48):
            start = (144 + y) * TRACE_RECORD_BYTES + 1
            scanline = start + TRACE_LEFT
            pixels = field[scanline:scanline + 512:2]
            left = field[start:scanline]
            right = field[scanline + 512:scanline + 512 + TRACE_RIGHT]
            assert len(left) - left.count(8) <= 4, (first + offset // TRACE_FIELD_BYTES, y + 144, "bright left border")
            assert right.count(8) == len(right), (first + offset // TRACE_FIELD_BYTES, y + 144, "bright right border")
            assert set(pixels) <= {0, 9}, (first + offset // TRACE_FIELD_BYTES, y + 144, "footer left PMODE4")
            for x in range(0, 256, 8):
                actual_footer.append(sum((color == 0) << (7 - bit)
                                         for bit, color in enumerate(pixels[x:x + 8])))
        if actual_footer == footer:
            published = True
        else:
            assert previous is not None and not published and actual_footer == previous, (
                "footer was neither the complete old nor the complete new viewport"
            )
    assert published, "new viewport never displayed"
    assert phases == {0, 1}, phases


def active_footer(field):
    return b"".join(field[y * TRACE_RECORD_BYTES + 1 + TRACE_LEFT:
                          y * TRACE_RECORD_BYTES + 1 + TRACE_LEFT + 512:2]
                     for y in range(144, 192))


def pmode_footer(footer):
    return bytes(0 if byte & (128 >> bit) else 9
                 for byte in footer for bit in range(8))


def check_loading_entry(trace, first, count, old_footer, native_pixels, *, allow_blank=False):
    """No field between the key and the loading screen may show alpha garbage."""
    previous = pmode_footer(old_footer)
    switched = False
    with trace.open("rb") as stream:
        stream.seek(first * TRACE_FIELD_BYTES)
        for number in range(first, count):
            pixels = active_footer(stream.read(TRACE_FIELD_BYTES))
            if pixels == native_pixels:
                switched = True
            else:
                assert not switched and (pixels == previous or allow_blank and set(pixels) == {8}), (
                    number, "invalid PMODE4 → LOADING field"
                )
    assert switched, "loading footer never appeared"


def check_loading_transition(trace, transition, footer):
    """The VDG may show the native loading footer, black, or the new bitmap."""
    first, native_pixels = transition
    native = bytearray([0x80] * 1536)
    for y in range(12, 24):
        native[y * 32 + 11:y * 32 + 21] = bytes.fromhex("0c0f0104090e072e2e2e")
    active = pmode_footer(footer)
    with trace.open("rb") as stream:
        end = stream.seek(0, os.SEEK_END) // TRACE_FIELD_BYTES
        stream.seek(first * TRACE_FIELD_BYTES)
        published = False
        for number in range(first, end):
            field = stream.read(TRACE_FIELD_BYTES)
            assert field[::TRACE_RECORD_BYTES] == bytes(range(192))
            raw = b"".join(field[(y + 1) * TRACE_RECORD_BYTES - 32:(y + 1) * TRACE_RECORD_BYTES]
                           for y in range(144, 192))
            pixels = active_footer(field)
            if pixels == active:
                published = True
                continue
            assert not published and ((raw == native and pixels == native_pixels) or set(pixels) == {8}), (
                number, "transition displayed neither LOADING, black, nor the new PMODE4 footer"
            )
    assert published, "transition never published the PMODE4 footer"


def expected_snare_frames():
    # The shipped MIDI has 384 ticks per quarter. After its one-bar lead-in
    # the snare starts on the eighth-note offbeat and repeats every quarter.
    beat = 384
    tempo_change = 75264
    denominator = beat * 1_000_000
    return [
        (50 * (min(tick, tempo_change) * 434782 + max(0, tick - tempo_change) * 389610)
         + denominator // 2) // denominator
        for tick in range(4 * beat + beat // 2, 134412, beat)
    ]


def verify_snare(remote, labels, manifest):
    all_cues = expected_snare_frames()
    assert manifest["snare_frames"] == all_cues
    cues = all_cues[:8]
    hold = manifest["snare_hold_frames"]
    assert hold == 4
    active_frames = {cue + offset for cue in cues for offset in range(hold)}
    seen = set()
    heard = set()
    previous_cursor = {}
    silence = labels["tiny_ebdt_silencio"] + 128
    snare = labels["tiny_ebdt_fechado"] + 128
    waveform = remote.read(labels["tiny_ebdt_triangle"], 256)
    pcm = remote.read(snare - 128, 256)
    frame_count = manifest["music_frames"]

    remote.until(labels["tiny_wobble_scan_done"])
    for _ in range(350):
        remote.until(labels["tiny_music_dac_write"])
        remaining = int.from_bytes(remote.read(0x283b, 2), "big")
        frame = frame_count - remaining - 1
        base = int.from_bytes(remote.read(labels["tiny_ebdt_pcm_base"] + 1, 2), "big")
        assert base == (snare if frame in active_frames else silence), (frame, base)
        if frame in active_frames:
            seen.add(frame)
            cue = max(cue for cue in cues if cue <= frame)
            state = remote.registers()
            cursor = state["b"] ^ 128
            if cue not in previous_cursor:
                assert frame == cue and cursor < 32, (frame, cursor)
            else:
                assert cursor >= previous_cursor[cue], (frame, cursor)
            previous_cursor[cue] = cursor
            tone = sum(waveform[remote.read(labels[f"tiny_music_phase_{v}"] + 1, 1)[0] ^ 128] for v in "abc")
            assert state["a"] & 0xfc == tone + pcm[cursor], (frame, cursor, state["a"])
            if pcm[cursor]:
                heard.add(cue)
        if frame > max(active_frames):
            break
        remote.until(labels["tiny_wobble_scan_done"])
    assert seen == active_frames and heard == set(cues), (seen, heard)
    print("Opening eight snare starts, DAC samples and intervening rests verified", flush=True)
    return cues


def verify_remaining_snare_cues(remote, labels, frame_count, hold, opening_cues):
    cues = expected_snare_frames()[len(opening_cues):]
    snare = labels["tiny_ebdt_fechado"] + 128
    silence = labels["tiny_ebdt_silencio"] + 128
    for start in cues:
        for frame, table in ((start, snare), (start + hold, silence)):
            remote.until(labels["tiny_ebdt_pcm_selected"])
            remaining = int.from_bytes(remote.read(0x283b, 2), "big")
            assert frame_count - remaining - 1 == frame, (frame, remaining)
            assert int.from_bytes(remote.read(labels["tiny_ebdt_pcm_base"] + 1, 2), "big") == table
            assert remote.read(0x283d, 1) == b"\0"
    print(f"All {len(opening_cues) + len(cues)} snare hits and releases verified through the score", flush=True)
    return opening_cues + cues


def start_resource_probe(remote, labels, map_path, heap_bytes):
    # Check the linked allocator's indexed stores before using its private
    # layout. The retained MC6809 arena uses 16-byte allocation blocks and
    # one u16 run entry per block before the four u16 counters.
    heap = labels["std::alloc::HEAP"]
    offset = heap_bytes + 2 * (heap_bytes // 16)
    symbol = f"<coco_runtime::arena::Arena<{heap_bytes}, {heap_bytes // 16}>>::allocate"
    rows = map_path.read_text().splitlines()
    row = next(i for i, line in enumerate(rows) if line.rstrip().endswith(symbol))
    start, _, size, _, section = rows[row - 1].split(maxsplit=4)
    assert ":(.text." in section and int(start, 16) == int(rows[row].split()[0], 16)
    opcodes = remote.read(int(start, 16), int(size, 16))
    for at in range(offset, offset + 8, 2):
        assert any(bytes([0xed, mode]) + at.to_bytes(2, "big") in opcodes for mode in (0x89, 0xa9, 0xc9)), (
            "unknown target arena counter layout", hex(at))
    address = heap + offset
    assert remote.read(address, 8) == bytes(8), "heap metrics are not empty at game entry"
    assert monitor(remote, "stack version") == "coco-stack-v1"
    assert not monitor(remote, "stack start 2f60 37f0 -1 -1 -1")
    return address


def finish_resource_probe(remote, address, heap_bytes):
    lo, hi, instructions, out_of_bounds = map(int, monitor(remote, "stack stop").split())
    assert instructions and not out_of_bounds and 0x2f60 <= lo <= hi <= 0x37f0, (lo, hi, instructions, out_of_bounds)
    live, peak, allocations, failures = struct.unpack(">4H", remote.read(address, 8))
    assert live == failures == 0 and 0 < peak <= heap_bytes and allocations > 0, (live, peak, allocations, failures)
    return dict(stack_top=0x37f0, stack_floor=0x2f60, stack_min=lo,
                peak_stack_bytes=0x37f0 - lo, observed_instructions=instructions,
                heap_capacity_bytes=heap_bytes, peak_heap_bytes=peak,
                allocations=allocations, allocation_failures=failures)


def run(build: Path, assets: Path, output: Path, trace: Path | None = None,
        language: str = "en", terminal: bool = False, full_score: bool = False,
        disk2: bool = False, disk2_fixture: Path | None = None, resources: bool = False, story_fault: str | None = None):
    map_path = build / "game/program.map"
    labels = symbols(map_path)
    manifest = json.loads((build / "manifest.json").read_text())
    output.mkdir(parents=True, exist_ok=True)
    autoboot = (build / "goblin.dsk").is_file()
    disk = output / ("goblin.dsk" if autoboot else "test.dsk")
    packaged = (build / disk.name).read_bytes()

    story_file = "STORYPT.CSV" if language == "pt-BR" else "STORY.CSV"
    files = read_files(packaged)
    if autoboot:
        assert files["BOOT.SYS"]["granules"] == [66, 67]
    if story_fault:
        boot = files.pop("BOOT.SYS")
        if story_fault == "missing":
            del files["SCENES.DAT"]
        else:
            files["SCENES.DAT"]["data"] = files["SCENES.DAT"]["data"][:1]
        packaged = disk_image([(name, f["type"], f["ascii"], f["data"]) for name, f in files.items()],
                              boot_track=boot["data"])
    disk.write_bytes(prepare(packaged, "GOBLIN.BAS" if autoboot else "TEST.BAS"))
    if story_file in files:
        csv_data = files[story_file]["data"]
    else:
        source_name = "story.pt-BR.csv" if language == "pt-BR" else "story.csv"
        csv_data = (build / "source" / source_name).read_bytes()
    story = scenes_from_csv(csv_data)
    os.environ.setdefault("XROAR", str(ROOT / ".tools/xroar-input/bin/xroar"))
    if trace is not None:
        os.environ["TINY_RASTER_TRACE"] = str(trace)
    events = []
    snare_verified = []
    scanline_fields = []
    phrase = json.loads((build / "scanline-phrase.json").read_text()) if manifest.get("scanline_music") else None
    probe_samples = ((build / "scanline-phrase.bin").read_bytes() if phrase else
                     (build / "scanline-tone.bin").read_bytes() if manifest.get("scanline_tone") else None)
    if probe_samples is not None and full_score:
        raise ValueError("Use a full-score build for --full-score.")
    resource_report = {}
    with CoCo(disk, output / "xroar.log", "decb", pseudo_regs=True, decb_autorun=autoboot) as machine:
        remote = machine.remote
        remote.sock.settimeout(12)
        release(remote)
        stack_guard = bytes(range(32))
        resource_intervals = []
        opening_plays = []

        def verify_opening():
            handoff_first = None
            if "VOICE.BIN" in files:
                voice = {
                    name: int(value.removeprefix("$"), 16)
                    for name, _, value in (
                        line.split() for line in (build / "goblin-voice.sym").read_text().splitlines()
                    )
                }
                remote.until(0x3400)
                assert remote.read(0x0fe0, 4608) == files["TITLE.DAT"]["data"][5:-5]
                narration = manifest.get("narration", {})
                wide = narration.get("codec") == "pcm4-silence-rle"
                if wide:
                    encoded = remote.read(voice["speech_data"], voice["speech_end"] - voice["speech_data"])
                    pcm = bytearray()
                    source = iter(encoded)
                    for sample in source:
                        run = next(source) if sample == 0 else 0
                        pcm.extend(bytes([0x88]) * run if run else bytes([sample]))
                    assert len(pcm) * 2 == narration["samples"]
                    remote.until(voice["play"])
                    assert remote.registers()["sam"] & 0x8000, "wide narration requires upper RAM"
                    assert remote.read(0x8000, len(pcm)) == pcm, "wide narration was not decoded exactly"
                    payload = pcm[:128]
                else:
                    payload = remote.read(voice["speech_data"], 128)
                start = ticks(remote)
                times = []
                for byte in payload:
                    for half, nibble in (("high", byte >> 4), ("low", byte & 15)):
                        remote.until(voice[f"voice_sample_{half}"] if wide else voice[f"{half}_low"] + 2)
                        assert remote.registers()["a"] >> 4 == nibble
                        times.append(ticks(remote))
                duration = sum((b - a) & 0xffffffff for a, b in zip(times, times[1:]))
                interval = (2 if wide else 4) * 912
                assert abs(duration / (len(times) - 1) - interval) <= 128, (
                    duration / (len(times) - 1), interval, [(b - a) & 0xffffffff for a, b in zip(times, times[1:])][:24]
                )
                if wide:
                    gaps = [(b - a) & 0xffffffff for a, b in zip(times, times[1:])]
                    # Strobes may move within a scanline at the title split.
                    # The full-clip duration below also checks the sample clock.
                    assert all(abs(gap - interval) <= 700 for gap in gaps), (
                        "wide narration timing", [(i, gap) for i, gap in enumerate(gaps) if abs(gap - interval) > 700]
                    )
                remote.until(voice["voice_done"])
                seconds = ((ticks(remote) - start) & 0xffffffff) / 14_318_180
                expected = (narration.get("samples", (voice["speech_end"] - voice["speech_data"]) * 2)
                            / narration.get("sample_rate", 3930))
                assert abs(seconds - expected) < .18, (seconds, expected)
                if "caption_data" in voice:
                    caption = remote.read(voice["caption_data"], 24 * 32)
                    caption_pixels = b"".join(caption[i:i + 32] * 2 for i in range(0, len(caption), 32))
                    assert remote.read(0x2200, 48 * 32) == caption_pixels
                    assert any(value != 0x80 for value in caption)
                if trace is not None:
                    title = files["TITLE.DAT"]["data"][5:-5]
                    with trace.open("rb") as stream:
                        last = stream.seek(0, os.SEEK_END) // TRACE_FIELD_BYTES - 1
                        stream.seek(last * TRACE_FIELD_BYTES)
                        field = stream.read(TRACE_FIELD_BYTES)
                    assert any(all(
                        field[(row + 1) * TRACE_RECORD_BYTES - 32:(row + 1) * TRACE_RECORD_BYTES]
                        == title[(row + phase) * 32:(row + phase + 1) * 32]
                        for row in range(140)
                    ) for phase in (0, 1)), "title raster was corrupted during narration"
                    if "caption_data" in voice:
                        assert any(all(
                            field[(row + shift + 1) * TRACE_RECORD_BYTES - 32:(row + shift + 1) * TRACE_RECORD_BYTES]
                            == caption_pixels[((row - 145) * 32):((row - 144) * 32)]
                            for row in range(148, 190)
                        ) for shift in (-1, 0, 1)), "caption was corrupted during narration"
                    # One field can still finish with the narration title.
                    handoff_first = last + 2
                print(f"Title narration verified for {seconds:.2f} s", flush=True)
                opening_plays.append(round(seconds, 2))
            return handoff_first

        def enter_game():
            remote.until(labels["std_banked_start"])
            remote.until(labels["tiny_game_run"])
            entry_dp = remote.registers()["dp"]
            heap_counters = None
            if resources:
                heap_counters = start_resource_probe(remote, labels, map_path, manifest["heap_bytes"])
            remote.write(0x2f40, stack_guard)
            pia = remote.read(0xff22, 1)
            raw_font = next((value for name, value in labels.items() if name.endswith("FONT_5X7")), None)
            if raw_font is not None:
                font = remote.read(raw_font, 1568)
            else:
                address = next(value for name, value in labels.items() if name.endswith("INDEXED_FOOTER_FONT"))
                font = bytes(value << 2 for value in remote.read(address, 1568))
            return entry_dp, heap_counters, pia, font

        handoff_first = verify_opening()
        entry_dp, heap_counters, pia, font = enter_game()

        def until(label):
            print(label, flush=True)
            remote.until(labels[label])

        def scanline_offset():
            if not phrase:
                return 0
            address = int.from_bytes(remote.read(labels["probe_phrase_current"], 2), "big")
            offset, odd = divmod(address - labels["probe_tone_samples"], 2)
            assert odd == 0 and 0 <= offset <= len(probe_samples) - 192, offset
            return offset

        def verify_scanline_tone(scrolling=False, *, at_scene=False):
            if not at_scene:
                remote.until(labels["tiny_probe_scene"])
            advanced = bool(remote.registers()["a"] & 1)
            offset = scanline_offset()
            lead = remote.read(labels["probe_lead_dac"], 1)[0] & 0xfc
            assert bool(remote.read(labels["tiny_footer_pending"], 1)[0]) == scrolling
            assert remote.read(0xff23, 1)[0] & 8, "the DAC mux is disabled"
            end = labels["tiny_wobble_scan_done"]
            watch = "2,ff20,1"
            remote.breakpoint(end)
            assert remote.command("Z" + watch) == "OK"
            writes = []
            try:
                for _ in range(192):
                    assert remote.command("c").startswith("S05")
                    assert remote.registers()["pc"] != end, "field ended before all 192 DAC writes"
                    writes.append((ticks(remote), remote.read(0xff20, 1)[0] & 0xfc))
                assert remote.command("c").startswith("S05")
                assert remote.registers()["pc"] == end, "unexpected DAC write after the visible field"
            finally:
                assert remote.command("z" + watch) == "OK"
                remote.breakpoint(end, False)
            observed = bytes(value for _, value in writes)
            field = probe_samples[offset:offset + 192]
            expected = field if advanced else bytes([lead]) + field[:-1]
            assert observed == expected, (scrolling, advanced, observed.hex(), expected.hex())
            gaps = [(right[0] - left[0]) & 0xffffffff for left, right in zip(writes, writes[1:])]
            # The DAC slot moves at the SAM/VDG split and in the copy loop.
            # Bound that phase shift to well under a horizontal period.
            bad_gaps = [(index, gap) for index, gap in enumerate(gaps) if abs(gap - 912) > 240]
            assert not bad_gaps, (scrolling, advanced, bad_gaps)
            scanline_fields.append({
                "advanced": advanced, "scrolling": scrolling, "writes": len(writes),
                "minimum_ticks": min(gaps), "maximum_ticks": max(gaps),
            })
            label = "music" if phrase else "tone"
            print(f"Scanline {label}: {len(writes)} writes, scrolling={scrolling}, gaps={min(gaps)}–{max(gaps)} ticks", flush=True)

        def ending_lines(message, narrative=None):
            lines = [message]
            if narrative:
                lines.append(narrative)
            lines.extend(["[1] Reiniciar" if language == "pt-BR" else "[1] Restart", "[2] BASIC"])
            return lines

        def verify(tag, top=0, message=None, scene_tag=None, ending_narrative=False):
            assert remote.read(0x2f40, len(stack_guard)) == stack_guard, "stack guard overwritten"
            actual_tag = remote.read(0x2808, 16).split(b"\0")[0].decode("ascii")
            assert actual_tag == tag, actual_tag
            if tag == "LANGUAGE":
                image = 2
                lines = ["Português / English?", "[1] Português", "[2] English"]
            else:
                scene = story[scene_tag or ("VAULT" if tag == "DISK2" else tag)]
                image = scene["image"]
                options = [f"[{i}] {text}" for i, (_, text) in enumerate(scene["options"], 1)]
                if tag == "DISK2":
                    lines = [
                        "Insira o disco 2 no drive 0." if language == "pt-BR" else "Insert Disk 2 in drive 0.",
                        "[1] Continuar" if language == "pt-BR" else "[1] Continue",
                        options[1],
                    ]
                else:
                    lines = [scene["text"], *options]
            if message is not None:
                lines = ending_lines(message, scene["text"] if ending_narrative else None)
            if tag == "LANGUAGE":
                crop = files["TITLE.DAT"]["data"]
                if "VOICE.BIN" in files:
                    crop = crop[5:-5]
            else:
                source = (assets / f"SC{image:02}-WOBBLE.BIN").read_bytes()
                crop = source[5 + 48 * 32:-5]
            assert remote.read(0x0fe0, 4608) == crop, tag
            rendered = remote.read(0x2200, 1536)
            expected = expected_footer(font, lines, top)
            assert rendered == expected[32:] + bytes(32), f"{tag}: footer glyphs differ"
            events.append(dict(tag=tag, scene=None if tag == "LANGUAGE" else image, scroll=top, message=message))
            print(tag, "RAM verified", flush=True)
            return crop, expected

        def press(key, held_tag=None):
            # The input fixture maps '[' to Shift+Down and LF to Enter.
            physical = ord("[") if key == "\n" else ord(key)
            monitor(remote, f"input key {physical} 1")
            until("tiny_wobble_scan_done")
            assert remote.registers()["b"] == ord(key), (key, remote.registers()["b"])
            if held_tag is not None:
                for _ in range(3):
                    until("tiny_wobble_scan_done")
                    assert remote.registers()["b"] == ord(key)
                    tag = remote.read(0x2808, 16).split(b"\0")[0].decode("ascii")
                    assert tag == held_tag, (key, tag)
            monitor(remote, "input reset")

        def check_restore():
            until("tiny_game_restored")
            returned = remote.registers()
            saved_s = int.from_bytes(remote.read(labels["tiny_game_saved_s"], 2), "big")
            assert returned["s"] == saved_s
            assert returned["dp"] == entry_dp
            actual_pia = remote.read(0xff22, 1)[0]
            assert actual_pia & 0xf8 == pia[0] & 0xf8, (hex(actual_pia), pia.hex())
            assert remote.read(0x400, 512) == b"\x60" * 512
            until("std_banked_resume")
            assert remote.read(labels["coco_exit_status"], 2) == b"\0\0"

        def check_basic_continued():
            remote.write(0x3e10, b"\0")
            assert remote.command("Z2,3e10,1") == "OK"
            try:
                assert remote.command("c") == "S05"
            except TimeoutError as error:
                remote.sock.sendall(b"\x03")
                remote.response()
                raise AssertionError(
                    f"BASIC did not resume: {remote.registers()}, "
                    f"text={remote.read(0x400, 160).hex()}"
                ) from error
            assert remote.read(0x3e10, 1) == b"B", "BASIC did not execute the line after EXEC"
            assert remote.command("z2,3e10,1") == "OK"
            assert not remote.registers()["sam"] & 0x8000, "ROM still disabled"

        def capture_position():
            return trace.stat().st_size // TRACE_FIELD_BYTES if trace is not None else None

        def check_fade(gains):
            times = []
            for gain in gains:
                remote.until(labels["tiny_music_fade_write"])
                level = remote.read(labels["music_fade_level"], 1)[0]
                low = remote.read(0x2839, 1)[0]
                state = remote.registers()
                assert state["b"] == ((level * gain // 8) & 0xfc) | low
                assert state["cc"] & 0x50 == 0x50
                times.append(ticks(remote))
            assert all(abs(((b - a) & 0xffffffff) - 4 * 912) <= 128
                       for a, b in zip(times, times[1:])), times
            print(f"Disk transition DAC fade verified at level {level}", flush=True)

        def check_loading(crop, before, old_footer):
            until("tiny_wobble_hold")
            if "tiny_music_fade_write" in labels:
                check_fade(range(7, -1, -1))
            until("coco_std_seek")  # CSV
            until("coco_std_seek")  # New scene image
            assert remote.read(0x0fe0, 4608) == crop, "loading replaced the previous image"
            glyphs = bytes.fromhex("0c0f0104090e072e2e2e")
            loading = remote.read(0x238b, 12 * 32)
            assert all(loading[y * 32:y * 32 + 10] == glyphs for y in range(12))
            if trace is not None:
                with trace.open("rb") as stream:
                    count = stream.seek(0, os.SEEK_END) // TRACE_FIELD_BYTES
                    stream.seek((count - 1) * TRACE_FIELD_BYTES)
                    field = stream.read(TRACE_FIELD_BYTES)
                for y in range(143):
                    end = (y + 1) * TRACE_RECORD_BYTES
                    assert field[end - 32:end] == crop[(y + 1) * 32:(y + 2) * 32], ("loading scene", y)
                for y in range(156, 168):
                    end = (y + 1) * TRACE_RECORD_BYTES
                    assert field[end - 21:end - 11] == glyphs, ("loading text", y)
            print("Loading preserves the previous scene", flush=True)
            if trace is not None:
                native_pixels = active_footer(field)
                check_loading_entry(trace, before, count, old_footer, native_pixels,
                                    allow_blank=probe_samples is not None)
                return count, native_pixels
            return None

        def verify_opening_handoff(handoff_first):
            if handoff_first is not None:
                until("tiny_wobble_start")
                with trace.open("rb") as stream:
                    end = stream.seek(0, os.SEEK_END) // TRACE_FIELD_BYTES
                    stream.seek(handoff_first * TRACE_FIELD_BYTES)
                    assert end > handoff_first
                    for number in range(handoff_first, end):
                        field = stream.read(TRACE_FIELD_BYTES)
                        for row in range(192):
                            start = row * TRACE_RECORD_BYTES + 1 + TRACE_LEFT
                            assert field.count(8, start, start + 512) == 512, (
                                number, row, "visible pixels during narration-to-menu handoff"
                            )
                print("Narration-to-menu handoff stayed black", flush=True)
        verify_opening_handoff(handoff_first)
        until("tiny_game_waiting")
        crop, footer = verify("LANGUAGE")
        for _ in range(4):
            remote.until(labels["tiny_wobble_scan_done"])
        if trace is not None:
            check_raster(trace, crop, footer)
            print("LANGUAGE both raster fields and borders verified", flush=True)
        before = capture_position()
        press("1" if language == "pt-BR" else "2")
        if story_fault:
            until("tiny_game_waiting")
            assert remote.read(0x2f40, len(stack_guard)) == stack_guard
            assert remote.read(0x2808, 9) == b"BEGINNING"
            assert remote.read(0x0fe0, 4608) == crop
            message = ("Cannot open SCENES.DAT" if story_fault == "missing"
                       else "Cannot read SCENES.DAT block")
            expected = expected_footer(font, ending_lines(message), 0)
            assert remote.read(0x2200, 1536) == expected[32:] + bytes(32)
            press("2")
            check_restore()
            check_basic_continued()
            result = dict(status="XROAR_PASS", story_fault=story_fault, message=message, restored_basic=True)
            (output / "wobble-console-xroar-smoke.json").write_text(json.dumps(result, indent=2) + "\n")
            print(f"Goblin returned to BASIC after {story_fault} SCENES.DAT", flush=True)
            return
        transition = check_loading(crop, before, footer)
        until("tiny_wobble_start")
        if "tiny_music_fade_write" in labels:
            check_fade(range(1, 9))
        until("tiny_game_waiting")
        _, footer = verify("BEGINNING")
        if trace is not None:
            for _ in range(4):
                remote.until(labels["tiny_wobble_scan_done"])
            check_loading_transition(trace, transition, footer)
        if probe_samples is not None:
            verify_scanline_tone()
            verify_scanline_tone()
        if phrase:
            expected_fields = [index for count, index in phrase for _ in range(count)]
            first_record = labels["probe_phrase_sequence"] + 3
            for _ in expected_fields:
                remote.until(labels["tiny_probe_scene"])
                cursor = int.from_bytes(remote.read(labels["probe_phrase_cursor"], 2), "big")
                remaining = remote.read(labels["probe_phrase_left"], 1)[0]
                if cursor == first_record and remaining == phrase[0][0]:
                    break
            else:
                raise AssertionError("scanline music did not restart at the first chord")
            for field, expected in enumerate(expected_fields):
                if field:
                    remote.until(labels["tiny_probe_scene"])
                assert scanline_offset() == expected, (field, expected)
                if field % 16 == 0:
                    verify_scanline_tone(at_scene=True)
            remote.until(labels["tiny_probe_scene"])
            assert scanline_offset() == expected_fields[0]
            print(f"{manifest['waveform']} music verified across {len(expected_fields)} fields and a loop", flush=True)
        if "tiny_music_dac_write" in labels:
            writes = []
            early_audio = "tiny_music_pre_scene" in labels
            full_footer = "tiny_ebdt_footer_last_write" in labels
            fast_scene = "tiny_music_fast_write" in labels
            scene_write = "tiny_music_fast_write" if fast_scene else "tiny_music_dac_write"
            # Sample several consecutive updates in a visible scene, well
            # away from the footer where the polling mixer is suspended.
            remote.until(labels["tiny_wobble_scan_done"])
            assert remote.read(0xff23, 1)[0] & 8, "sound mux is disabled"
            assert remote.read(0xff01, 1)[0] & 8 == 0 and remote.read(0xff03, 1)[0] & 8 == 0, (
                "PIA 0 is not routing the internal DAC"
            )
            for _ in range(60):
                if early_audio:
                    remote.until(labels["tiny_music_scene"])
                remote.until(labels[scene_write])
                if any(remote.read(labels[f"tiny_music_step_{voice}"] + 1, 2) != b"\0\0"
                       for voice in "abc"):
                    break
                remote.until(labels["tiny_wobble_scan_done"])
            else:
                raise AssertionError("no audible note within one second")
            fast_steps = [
                int.from_bytes(remote.read(labels[f"fast_step_{v}"] + 1, 2), "big")
                for v in "abc"
            ] if fast_scene else []
            last_fast_phases = None
            for index in range(24):
                if index:
                    remote.until(labels[scene_write])
                if writes:
                    assert remote.read(0xff20, 1)[0] & 0xfc == writes[-1][1] & 0xfc
                registers = remote.registers()
                assert registers["cc"] & 0x50 == 0x50, "IRQ or FIRQ enabled in polling mixer"
                if manifest.get("pcm_percussion") is False and "tiny_ebdt_pcm_base" in labels:
                    pcm_base = int.from_bytes(remote.read(labels["tiny_ebdt_pcm_base"] + 1, 2), "big")
                    assert pcm_base == labels["tiny_ebdt_silencio"] + 128
                    assert remote.read(pcm_base - 128, 256) == bytes(256)
                writes.append((ticks(remote), registers["a"]))
                if fast_scene:
                    phases = [
                        int.from_bytes(remote.read(labels[f"tiny_music_phase_{v}"] + 1, 2), "big")
                        for v in "abc"
                    ]
                    if last_fast_phases is not None:
                        assert all(phase == (old + step) & 0xffff
                                   for phase, old, step in zip(phases, last_fast_phases, fast_steps))
                    last_fast_phases = phases
            assert len({value for _, value in writes}) > 1, "DAC output did not oscillate"
            intervals = [((b - a) & 0xffffffff) for (a, _), (b, _) in zip(writes, writes[1:])]
            scene_hs = 3 if fast_scene else 4
            assert all(abs(interval - scene_hs * 912) <= (320 if fast_scene and index == 0 else 160)
                       for index, interval in enumerate(intervals)), intervals
            if "tiny_ebdt_footer_write" in labels:
                for _ in range(12 if fast_scene else 4):
                    remote.until(labels[scene_write])
                scene_end = ticks(remote)
                phase = [
                    int.from_bytes(remote.read(labels[f"tiny_music_phase_{v}"] + 1, 2), "big")
                    for v in "abc"
                ]
                step = [
                    int.from_bytes(remote.read(labels[f"tiny_music_step_{v}"] + 1, 2), "big")
                    for v in "abc"
                ]
                triangle = remote.read(labels["tiny_ebdt_triangle"], 256)
                pcm = int.from_bytes(remote.read(labels["tiny_ebdt_pcm_base"] + 1, 2), "big")
                pcm_position = remote.read(0x283d, 1)[0]
                footer_times = []
                footer_count = 12 if full_footer else 6
                footer_stride = 1 if full_footer else 2
                if full_footer:
                    remote.until(labels["tiny_ebdt_footer_buffered"])
                    build_ticks = (ticks(remote) - scene_end) & 0xffffffff
                    assert 24 * 912 <= build_ticks < 29 * 912, build_ticks
                for index in range(footer_count):
                    last = full_footer and index == footer_count - 1
                    marker = "tiny_ebdt_footer_last_write" if last else "tiny_ebdt_footer_write"
                    remote.until(labels[marker])
                    state = remote.registers()
                    assert state["cc"] & 0x50 == 0x50
                    assert state["x"] + 1 == labels["tiny_ebdt_footer"] + index
                    assert state["a"] == remote.read(state["x"] + 1, 1)[0]
                    periods = (10 if fast_scene else 9) + footer_stride * index
                    tone = sum(
                        triangle[(((p + periods * s) & 0xffff) >> 8) ^ 128]
                        for p, s in zip(phase, step)
                    )
                    percussion = remote.read(pcm - 128 + min(255, pcm_position + periods - 1), 1)[0]
                    assert state["a"] & 0xfc == tone + percussion, (
                        index, state["a"], tone, percussion, phase, step, pcm_position,
                        hex(state["x"]), hex(labels["tiny_ebdt_footer"]), ticks(remote) - scene_end,
                        remote.read(labels["tiny_ebdt_footer"], footer_count).hex(),
                    )
                    footer_times.append(ticks(remote))
                first_gap = (footer_times[0] - scene_end) & 0xffffffff
                # The footer starts on a raster line, not on an exact
                # multiple of the scene oscillator's sample period.
                assert abs(first_gap - (10 if fast_scene else 9) * 4 * 912) <= 3 * 912, first_gap
                for first, second in zip(footer_times, footer_times[1:]):
                    assert (second - first) & 0xffffffff == 4 * footer_stride * 912, footer_times
                print(f"{footer_count} footer DAC updates, one every {4 * footer_stride} scanlines", flush=True)
                if early_audio:
                    blank_times = []
                    if "tiny_music_blank" in labels:
                        remote.until(labels["tiny_music_blank_write"])
                        blank_times.append(ticks(remote))
                    remote.until(labels["tiny_music_pre_scene"])
                    early_times = []
                    for _ in range(8):
                        remote.until(labels["tiny_music_dac_write"])
                        early_times.append(ticks(remote))
                    remote.until(labels["tiny_music_scene"])
                    remote.until(labels[scene_write])
                    spans = [footer_times[-1], *blank_times, *early_times, ticks(remote)]
                    gaps = [(b - a) & 0xffffffff for a, b in zip(spans, spans[1:])]
                    assert max(gaps) < 50 * 912, gaps
                    for times in (blank_times, early_times):
                        assert all(abs(((b - a) & 0xffffffff) - 4 * 912) <= 128
                                   for a, b in zip(times, times[1:])), times
                    longest_hold = max(first_gap, *gaps)
                    print(f"Scene cadence {scene_hs} HS, longest sampled hold {longest_hold / 14_318.18:.2f} ms", flush=True)
                else:
                    remote.until(labels["tiny_music_dac_write"])
                    gap = (ticks(remote) - footer_times[-1]) & 0xffffffff
                    assert gap < 100 * 912, gap
                    print(f"Six footer DAC updates, then {gap / 14_318.18:.2f} ms until the scene", flush=True)
            if "tiny_ebdt_song_loop" in labels:
                if "tiny_ebdt_triangle" in labels:
                    triangle = remote.read(labels["tiny_ebdt_triangle"], 256)
                    previous = None
                    gaps = 0
                    field_gaps = window_gaps = 0
                    observed = []
                    for _ in range(660):
                        remote.until(labels["tiny_music_dac_write"])
                        now = ticks(remote)
                        phases = [
                            int.from_bytes(remote.read(labels[f"tiny_music_phase_{v}"] + 1, 2), "big")
                            for v in "abc"
                        ]
                        steps = [
                            int.from_bytes(remote.read(labels[f"tiny_music_step_{v}"] + 1, 2), "big")
                            for v in "abc"
                        ]
                        tones = sum(triangle[(phase >> 8) ^ 128] for phase in phases)
                        pcm_end = remote.read(0x283d, 1)[0]
                        pcm_base = int.from_bytes(remote.read(labels["tiny_ebdt_pcm_base"] + 1, 2), "big")
                        pcm = remote.read(pcm_base - 128 + max(0, pcm_end - 1), 1)[0]
                        state = remote.registers()
                        assert state["a"] & 0xfc == tones + pcm
                        if previous is not None:
                            then, old_phases, old_steps = previous
                            elapsed = (now - then) & 0xffffffff
                            if elapsed > 4 * 912 + 128:
                                observed.append((elapsed, old_steps, steps))
                                if early_audio:
                                    field_boundary = elapsed > 24 * 912
                                    if field_boundary:
                                        # The previous field's parity still
                                        # controls the gap here.
                                        parity = remote.read(labels["tiny_wobble_delay"], 1)[0] & 1
                                        slots = 28 + parity if not fast_scene else 58 + parity
                                    else:
                                        slots = 3
                                    assert abs(elapsed - slots * 4 * 912) <= 6 * 912, (elapsed, slots)
                                else:
                                    slots = round(elapsed / (4 * 912))
                                for phase, old_phase, step, old_step in zip(phases, old_phases, steps, old_steps):
                                    if step and old_step:
                                        extra = 36 * round(old_step * 3 / 4) - 27 * old_step if fast_scene and field_boundary else 0
                                        assert phase == (old_phase + (slots - 1) * old_step + step + extra) & 0xffff, (
                                            elapsed, slots, phase, old_phase, step, old_step
                                        )
                                        gaps += 1
                                        if early_audio:
                                            if field_boundary:
                                                field_gaps += 1
                                            else:
                                                window_gaps += 1
                        previous = now, phases, steps
                        enough_gaps = field_gaps and (window_gaps or fast_scene) if early_audio else gaps >= 2
                        if enough_gaps:
                            break
                    assert gaps, ("no active tone checked across a raster gap", observed)
                    if early_audio:
                        assert field_gaps and (window_gaps or fast_scene), observed
                    print("DAC waveform and phase across raster gaps verified", flush=True)
                remaining = int.from_bytes(remote.read(0x283b, 2), "big")
                frame_count = manifest.get("music_frames") or 6048
                assert frame_count - 150 < remaining < frame_count, remaining
                if manifest.get("snare_frames"):
                    snare_verified = verify_snare(remote, labels, manifest)
                    remaining = int.from_bytes(remote.read(0x283b, 2), "big")
                if full_score:
                    expected_seconds = remaining / 50
                    start = ticks(remote)
                    if snare_verified:
                        snare_verified = verify_remaining_snare_cues(
                            remote, labels, frame_count, manifest["snare_hold_frames"], snare_verified,
                        )
                    until("tiny_ebdt_song_loop")
                    elapsed = (ticks(remote) - start) & 0xffffffff
                    seconds = elapsed / 14_318_180
                    assert abs(seconds - expected_seconds) < 2, (seconds, expected_seconds)
                    remote.until(labels["tiny_wobble_scan_done"])
                    remaining = int.from_bytes(remote.read(0x283b, 2), "big")
                    assert remaining == frame_count - 1, remaining
                    print(f"Complete score reached its loop after {seconds:.2f} s", flush=True)
                print("Music DAC waveform and four-HS cadence verified", flush=True)
            else:
                score, end = labels["tiny_music_score"], labels["tiny_music_end"]
                cursor = int.from_bytes(remote.read(0x2832, 2), "big")
                assert score < cursor <= end and (cursor - score) % 4 == 0
                assert remote.command("Z2,2832,2") == "OK"
                iterations = (end - score) // 4 + 1
                for _ in range(iterations):
                    assert remote.command("c") == "S05"
                    expected = score + 4 if cursor == end else cursor + 4
                    cursor = int.from_bytes(remote.read(0x2832, 2), "big")
                    assert cursor == expected, (cursor, expected)
                assert remote.command("z2,2832,2") == "OK"
                print("Music DAC waveform, four-HS cadence and score loop verified", flush=True)
        press("0", held_tag="BEGINNING")
        remote.until(labels["tiny_wobble_scan_done"])
        crop, footer = verify("BEGINNING")
        before = capture_position()
        press("1", held_tag="BEGINNING")
        transition = check_loading(crop, before, footer)
        until("tiny_game_waiting")
        crop, footer = verify("ENTRY")
        if trace is not None:
            for _ in range(4):
                remote.until(labels["tiny_wobble_scan_done"])
            check_loading_transition(trace, transition, footer)
            check_raster(trace, crop, footer)
            print("Loading transitions verified across all fields", flush=True)

        def scroll(key, top, previous, tag="ENTRY", scene_first=0, ending_message=None):
            first = trace.stat().st_size // TRACE_FIELD_BYTES if trace is not None else None
            press(key)
            until("tiny_game_waiting")
            if probe_samples is not None:
                previous_scroll = next((field for field in reversed(scanline_fields) if field["scrolling"]), None)
                next_advanced = not (remote.read(labels["tiny_wobble_delay"], 1)[0] & 1)
                if previous_scroll is not None and previous_scroll["advanced"] == next_advanced:
                    # Keep the row pointers queued while delaying publication by
                    # one field, so the same copy runs in the opposite phase.
                    pending = labels["tiny_footer_pending"]
                    assert remote.read(pending, 1) == b"\1"
                    remote.write(pending, b"\0")
                    until("tiny_wobble_scan_done")
                    remote.write(pending, b"\1")
                verify_scanline_tone(scrolling=True)
            scroll_marker = "tiny_music_scroll_write" if "tiny_music_scroll_write" in labels else "tiny_music_scroll"
            if scroll_marker in labels:
                remote.until(labels["tiny_music_pre_scene"])
                for _ in range(8):
                    remote.until(labels["tiny_music_dac_write"])
                before_copy = ticks(remote)
                phases = [
                    int.from_bytes(remote.read(labels[f"tiny_music_phase_{v}"] + 1, 2), "big")
                    for v in "abc"
                ]
                steps = [
                    int.from_bytes(remote.read(labels[f"tiny_music_step_{v}"] + 1, 2), "big")
                    for v in "abc"
                ]
                interleaved = scroll_marker == "tiny_music_scroll_write"
                if not interleaved:
                    remote.until(labels[scroll_marker])
                times = []
                for index in range(4):
                    remote.until(labels[scroll_marker if interleaved else "tiny_music_dac_write"])
                    assert remote.read(0x283e, 1) == b"\1"
                    for voice, phase, step in zip("abc", phases, steps):
                        actual = int.from_bytes(remote.read(labels[f"tiny_music_phase_{voice}"] + 1, 2), "big")
                        periods = 9 + 8 * index if interleaved else 33 + index
                        assert actual == (phase + periods * step) & 0xffff
                    times.append(ticks(remote))
                assert abs(((times[0] - before_copy) & 0xffffffff) - (9 if interleaved else 33) * 4 * 912) <= 5 * 912, (times[0], before_copy)
                assert all(abs(((b - a) & 0xffffffff) - (32 if interleaved else 4) * 912) <= (256 if interleaved else 160)
                           for a, b in zip(times, times[1:])), times
                print("Four DAC writes and oscillator phase during scrolling verified", flush=True)
            until("tiny_wobble_scan_done")
            crop, current = verify(tag, top, message=ending_message, ending_narrative=ending_message is not None)
            if trace is not None:
                for _ in range(3):
                    remote.until(labels["tiny_wobble_scan_done"])
                check_raster(trace, crop, current, since=first, previous=previous, scene_first=scene_first)
            return current

        footer = scroll("\n", 1, footer)
        footer = scroll("^", 0, footer)
        entry = story["ENTRY"]
        entry_lines = [entry["text"], *(f"[{i}] {text}" for i, (_, text) in enumerate(entry["options"], 1))]
        page_top = min(4, max(0, len(text_rows(entry_lines)) - 4))
        footer = scroll(" ", page_top, footer)
        footer = scroll("\b", 0, footer)
        print("ENTRY both scroll directions verified across all fields", flush=True)
        def load_scene(key, tag, crop, footer, ending_message=None):
            before = capture_position()
            press(key)
            transition = check_loading(crop, before, footer)
            until("tiny_game_waiting")
            crop, footer = verify(tag, message=ending_message, ending_narrative=ending_message is not None)
            if trace is not None:
                for _ in range(4):
                    remote.until(labels["tiny_wobble_scan_done"])
                check_loading_transition(trace, transition, footer)
            return crop, footer

        def reach_ending(crop, footer, exercise_review=False):
            if terminal:
                message = "Você morreu :(" if language == "pt-BR" else "You're DEAD :("
                _, footer = load_scene("1", "DROP", crop, footer, ending_message=message)
                bottom = max(0, len(text_rows(ending_lines(message, story["DROP"]["text"]))) - 4)
                for top in range(0, bottom, 4):
                    # DROP, like REVIEW, exposes the phase edge on scanline zero.
                    footer = scroll(" ", min(top + 4, bottom), footer, tag="DROP",
                                    scene_first=1, ending_message=message)
                print("Ending description precedes the Restart and BASIC choices", flush=True)
                return
            for key, tag in zip("212221131", (
                "BACKPACK", "LIGHT", "RIGHT", "EXAMINE", "DAGGER", "REVIEW", "HAPPEN", "STONE", "CORPSE"
            )):
                crop, footer = load_scene(key, tag, crop, footer)
                if trace is not None and exercise_review and tag == "REVIEW":
                    # REVIEW exposes the existing Wobblemode phase edge
                    # on the first scanline. Check all footer pixels and
                    # both phases from the second illustration scanline.
                    check_raster(trace, crop, footer, scene_first=1)
                    footer = scroll("\n", 1, footer, tag=tag, scene_first=1)
                    footer = scroll("^", 0, footer, tag=tag, scene_first=1)
                    print("REVIEW scroll and right border verified", flush=True)
            if "VAULT" in story:
                load_scene("1", "VAULT", crop, footer)
                return
            press("1")
            until("tiny_game_waiting")
            until("tiny_wobble_scan_done")
            verify("VAULT", message="Fim da história." if language == "pt-BR" else "End of the story.",
                   scene_tag="CORPSE")

        reach_ending(crop, footer, exercise_review=True)
        if not terminal and "VAULT" in story:
            _, footer = verify("VAULT")
            vault = story["VAULT"]
            vault_lines = [vault["text"], *(f"[{i}] {text}" for i, (_, text) in enumerate(vault["options"], 1))]
            bottom = max(0, len(text_rows(vault_lines)) - 4)
            if bottom:
                scroll(" ", min(4, bottom), footer, tag="VAULT")
            print("VAULT shows its options below the description", flush=True)
            if disk2:
                press("1")
                until("tiny_game_waiting")
                until("tiny_wobble_scan_done")
                crop, footer = verify("DISK2")
                if trace is not None:
                    for _ in range(3):
                        remote.until(labels["tiny_wobble_scan_done"])
                    check_raster(trace, crop, footer)
                assert remote.read(0x2829, 1) == b"\0", "Disk 2 boot requested before confirmation"
                if disk2_fixture is not None:
                    remote.write(BOOT_MARKER_ADDRESS, b"\0" * len(BOOT_MARKER))
                    response = monitor(remote, f"disk0 {disk2_fixture}")
                    assert not response, f"XRoar could not swap drive 0: {response}"
                press("1")
            else:
                press("2")
        else:
            press("1")
            if resources:
                until("tiny_game_returned")
                resource_intervals.append(finish_resource_probe(remote, heap_counters, manifest["heap_bytes"]))
            check_restore()
            assert remote.read(0x2829, 1) == b"\1", "BASIC wasn't asked to replay the opening"
            handoff_first = verify_opening()
            entry_dp, heap_counters, pia, font = enter_game()
            verify_opening_handoff(handoff_first)
            until("tiny_game_waiting")
            until("tiny_wobble_scan_done")
            crop, footer = verify("LANGUAGE")
            assert len(opening_plays) == 2
            if "tiny_music_start" in labels:
                assert remote.read(0x2830, 1) == b"\0", "music continued into the title"
            if trace is not None:
                for _ in range(3):
                    remote.until(labels["tiny_wobble_scan_done"])
                check_raster(trace, crop, footer)
            print("Restart replayed the first screen and narration, then reopened the language menu", flush=True)
            crop, footer = load_scene("1" if language == "pt-BR" else "2", "BEGINNING", crop, footer)
            crop, footer = load_scene("1", "ENTRY", crop, footer)
            reach_ending(crop, footer)
            press("2")
        if resources:
            until("tiny_game_returned")
            resource_intervals.append(finish_resource_probe(remote, heap_counters, manifest["heap_bytes"]))
            resource_report = resource_intervals[-1].copy()
            if len(resource_intervals) > 1:
                for key in ("peak_stack_bytes", "peak_heap_bytes"):
                    resource_report[key] = max(sample[key] for sample in resource_intervals)
                resource_report["stack_min"] = min(sample["stack_min"] for sample in resource_intervals)
                for key in ("observed_instructions", "allocations", "allocation_failures"):
                    resource_report[key] = sum(sample[key] for sample in resource_intervals)
            print(f"Peak Rust heap and game stack: {resource_report['peak_heap_bytes']} and "
                  f"{resource_report['peak_stack_bytes']} bytes", flush=True)
        check_restore()
        if disk2:
            assert remote.read(0x2829, 1) == b"\2"
            remote.until(0xdf00)  # Disk BASIC 1.1 DOS command, after the game restored ROM.
            assert not remote.registers()["sam"] & 0x8000
            print("VAULT confirmation handed off to Disk BASIC DOS in drive 0", flush=True)
            result = {
                "status": "XROAR_PASS", "events": events, "disk2_dos_handoff": True,
                "snare_frames_verified": snare_verified, "opening_playback_seconds": opening_plays,
            }
            if resources:
                result["resources"] = resource_report
            if disk2_fixture is not None:
                watch_address = BOOT_MARKER_ADDRESS + len(BOOT_MARKER) - 1
                assert remote.command(f"Z2,{watch_address:x},1") == "OK"
                assert remote.command("c") == "S05"
                actual = remote.read(BOOT_MARKER_ADDRESS, len(BOOT_MARKER))
                assert actual == BOOT_MARKER, f"Disk 2 fixture boot marker: {actual.hex()}"
                result["disk2_fixture_booted"] = True
                print("Disk 2 fixture ran from the swapped disk", flush=True)
            (output / "wobble-console-xroar-smoke.json").write_text(json.dumps(result, indent=2) + "\n")
            return
        check_basic_continued()

    result = dict(status="XROAR_PASS", events=events, footer_ram_verified=True, digital_raster_verified=trace is not None, restored_basic=True,
                  snare_frames_verified=snare_verified, opening_playback_seconds=opening_plays)
    if resources:
        result["resources"] = resource_report
    if probe_samples is not None:
        assert {(case["advanced"], case["scrolling"]) for case in scanline_fields} == {
            (False, False), (True, False), (False, True), (True, True),
        }, scanline_fields
        result["scanline_tone"] = scanline_fields
        if phrase:
            result["scanline_music"] = {"fields": sum(count for count, _ in phrase), "sample_windows": len(phrase)}
    (output / "wobble-console-xroar-smoke.json").write_text(json.dumps(result, indent=2) + "\n")
    print("Tiny Adventure Wobblemode/PMODE4 XRoar smoke: PASS (navigation, glyph RAM, BASIC restore)")


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--build", type=Path, default=ROOT / "build/goblin")
    parser.add_argument("--assets", type=Path, default=ROOT / "examples/goblin/assets")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--language", choices=["en", "pt-BR"], default="en")
    parser.add_argument("--terminal", action="store_true", help="exercise the DROP ending instead of the successful route")
    parser.add_argument("--disk2", action="store_true", help="confirm the VAULT disk prompt and stop at Disk BASIC DOS")
    parser.add_argument("--disk2-fixture", type=Path, help="mount a bootable test fixture at the VAULT prompt and verify it runs")
    parser.add_argument("--full-score", action="store_true", help="wait for the complete EBDT loop")
    parser.add_argument("--raster-trace", type=Path, help="capture with the patched XRoar selected by XROAR")
    parser.add_argument("--resources", action="store_true", help="measure heap and stack with the stack/input XRoar")
    parser.add_argument("--story-fault", choices=["missing", "truncated"], help="damage SCENES.DAT in the test copy")
    args = parser.parse_args()
    if args.story_fault and (args.language != "en" or args.terminal or args.full_score
                             or args.disk2 or args.disk2_fixture or args.resources or args.raster_trace):
        parser.error("the story fault check uses the English error menu and returns directly to BASIC")
    if args.resources:
        os.environ.setdefault("XROAR", str(ROOT / ".tools/xroar-stack-input/bin/xroar"))
    if (args.disk2 or args.disk2_fixture) and args.terminal:
        parser.error("the disk swap requires the successful route")
    if args.disk2_fixture and not args.disk2_fixture.is_file():
        parser.error("the Disk 2 fixture does not exist")
    build = args.build.resolve()
    output = (args.output or build / "xroar-console-smoke").resolve()
    trace = args.raster_trace.resolve() if args.raster_trace else None
    fixture = args.disk2_fixture.resolve() if args.disk2_fixture else None
    run(build, args.assets.resolve(), output, trace, args.language, args.terminal,
        args.full_score, args.disk2 or fixture is not None, fixture, args.resources, args.story_fault)


if __name__ == "__main__":
    main()
