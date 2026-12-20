#!/usr/bin/env python3
"""Exercise the Wobblemode/PMODE4 game in XRoar and verify the contiguous video region."""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from coco import CoCo  # noqa: E402
from smoke import symbols  # noqa: E402
from std_disk_gate import prepare, release  # noqa: E402
from bench_measure import monitor, ticks  # noqa: E402
from ebdt_disk import read_files  # noqa: E402
from test_tiny_adventure_graphics import expected_footer, scenes_from_csv, text_rows  # noqa: E402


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


def check_loading_entry(trace, first, count, old_footer, native_pixels):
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
                assert not switched and pixels == previous, (number, "invalid PMODE4 → LOADING field")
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


def run(build: Path, assets: Path, output: Path, trace: Path | None = None,
        language: str = "en", terminal: bool = False, full_score: bool = False):
    labels = symbols(build / "game/program.map")
    output.mkdir(parents=True, exist_ok=True)
    disk = output / "test.dsk"
    packaged = (build / "test.dsk").read_bytes()
    disk.write_bytes(prepare(packaged))
    story_file = "STORYPT.CSV" if language == "pt-BR" else "STORY.CSV"
    files = read_files(packaged)
    story = scenes_from_csv(files[story_file]["data"])
    os.environ.setdefault("XROAR", str(ROOT / ".tools/xroar-input/bin/xroar"))
    if trace is not None:
        os.environ["TINY_RASTER_TRACE"] = str(trace)
    events = []
    with CoCo(disk, output / "xroar.log", "decb", pseudo_regs=True) as machine:
        remote = machine.remote
        remote.sock.settimeout(12)
        release(remote)
        remote.until(labels["std_banked_start"])
        remote.until(labels["tiny_game_run"])
        entry_dp = remote.registers()["dp"]
        stack_guard = bytes(range(32))
        remote.write(0x2f40, stack_guard)
        pia = remote.read(0xff22, 1)
        font = remote.read(next(value for name, value in labels.items() if name.endswith("FONT_5X7")), 1568)

        def until(label):
            print(label, flush=True)
            remote.until(labels[label])

        def verify(tag, top=0, message=None):
            assert remote.read(0x2f40, len(stack_guard)) == stack_guard, "stack guard overwritten"
            actual_tag = remote.read(0x2808, 16).split(b"\0")[0].decode("ascii")
            assert actual_tag == tag, actual_tag
            if tag == "LANGUAGE":
                image = 2
                lines = ["Português / English?", "[1] Português", "[2] English"]
            else:
                scene = story[tag]
                image = scene["image"]
                lines = [scene["text"], *(f"[{i}] {text}" for i, (_, text) in enumerate(scene["options"]))]
            if message is not None:
                lines = [message, "Enter/Q: BASIC"]
            if tag == "LANGUAGE":
                crop = files["TITLE.DAT"]["data"]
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

        def capture_position():
            return trace.stat().st_size // TRACE_FIELD_BYTES if trace is not None else None

        def check_loading(crop, before, old_footer):
            until("tiny_wobble_hold")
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
                check_loading_entry(trace, before, count, old_footer, native_pixels)
                return count, native_pixels
            return None

        until("tiny_game_waiting")
        crop, footer = verify("LANGUAGE")
        for _ in range(4):
            remote.until(labels["tiny_wobble_scan_done"])
        if trace is not None:
            check_raster(trace, crop, footer)
            print("LANGUAGE both raster fields and borders verified", flush=True)
        before = capture_position()
        press("1" if language == "pt-BR" else "2")
        transition = check_loading(crop, before, footer)
        until("tiny_wobble_start")
        until("tiny_game_waiting")
        _, footer = verify("BEGINNING")
        if trace is not None:
            for _ in range(4):
                remote.until(labels["tiny_wobble_scan_done"])
            check_loading_transition(trace, transition, footer)
        if "tiny_music_dac_write" in labels:
            writes = []
            early_audio = "tiny_music_pre_scene" in labels
            # Sample several consecutive updates in a visible scene, well
            # away from the footer where the polling mixer is suspended.
            remote.until(labels["tiny_wobble_scan_done"])
            assert remote.read(0xff23, 1)[0] & 8, "sound mux is disabled"
            assert remote.read(0xff01, 1)[0] & 8 == 0 and remote.read(0xff03, 1)[0] & 8 == 0, (
                "PIA 0 is not routing the internal DAC"
            )
            if "tiny_ebdt_pcm_base" in labels:
                # The opening percussion enters before the first pitched
                # note. Observe a nonzero sample without forcing a hit.
                for _ in range(20):
                    remote.until(labels["tiny_music_dac_write"])
                    pcm_base = int.from_bytes(remote.read(labels["tiny_ebdt_pcm_base"] + 1, 2), "big")
                    if pcm_base != labels["tiny_ebdt_silencio"] + 128:
                        position = remote.read(0x283d, 1)[0]
                        expected = remote.read(pcm_base - 128 + position - 1, 1)[0]
                        assert expected and remote.registers()["a"] & 0xfc == expected
                        assert all(
                            remote.read(labels[f"tiny_music_step_{v}"] + 1, 2) == b"\0\0"
                            for v in "abc"
                        ), "opening DAC output was not isolated percussion"
                        break
                    remote.until(labels["tiny_wobble_scan_done"])
                else:
                    raise AssertionError("no PCM hit in the opening fields")
            for _ in range(60):
                if early_audio:
                    remote.until(labels["tiny_music_scene"])
                remote.until(labels["tiny_music_dac_write"])
                if any(remote.read(labels[f"tiny_music_step_{voice}"] + 1, 2) != b"\0\0"
                       for voice in "abc"):
                    break
                remote.until(labels["tiny_wobble_scan_done"])
            else:
                raise AssertionError("no audible note within one second")
            for index in range(24):
                if index:
                    remote.until(labels["tiny_music_dac_write"])
                if writes:
                    assert remote.read(0xff20, 1)[0] & 0xfc == writes[-1][1] & 0xfc
                registers = remote.registers()
                assert registers["cc"] & 0x50 == 0x50, "IRQ or FIRQ enabled in polling mixer"
                writes.append((ticks(remote), registers["a"]))
            assert len({value for _, value in writes}) > 1, "DAC output did not oscillate"
            intervals = [((b - a) & 0xffffffff) for (a, _), (b, _) in zip(writes, writes[1:])]
            assert all(abs(interval - 4 * 912) <= 128 for interval in intervals), intervals
            if "tiny_ebdt_footer_write" in labels:
                for _ in range(4):
                    remote.until(labels["tiny_music_dac_write"])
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
                for index in range(6):
                    remote.until(labels["tiny_ebdt_footer_write"])
                    state = remote.registers()
                    assert state["cc"] & 0x50 == 0x50
                    assert state["a"] == remote.read(state["x"] + 1, 1)[0]
                    periods = 9 + 2 * index
                    tone = sum(
                        triangle[(((p + periods * s) & 0xffff) >> 8) ^ 128]
                        for p, s in zip(phase, step)
                    )
                    percussion = remote.read(pcm - 128 + min(255, pcm_position + periods - 1), 1)[0]
                    assert state["a"] & 0xfc == tone + percussion, (
                        index, state["a"], tone, percussion, phase, step, pcm_position,
                        hex(state["x"]), hex(labels["tiny_ebdt_footer"]), ticks(remote) - scene_end,
                        remote.read(labels["tiny_ebdt_footer"], 6).hex(),
                    )
                    footer_times.append(ticks(remote))
                first_gap = (footer_times[0] - scene_end) & 0xffffffff
                assert abs(first_gap - 9 * 4 * 912) <= 2 * 912 + 128, first_gap
                for first, second in zip(footer_times, footer_times[1:]):
                    assert (second - first) & 0xffffffff == 8 * 912, footer_times
                if early_audio:
                    remote.until(labels["tiny_music_pre_scene"])
                    early_times = []
                    for _ in range(8):
                        remote.until(labels["tiny_music_dac_write"])
                        early_times.append(ticks(remote))
                    remote.until(labels["tiny_music_scene"])
                    remote.until(labels["tiny_music_dac_write"])
                    spans = [footer_times[-1], *early_times, ticks(remote)]
                    gaps = [(b - a) & 0xffffffff for a, b in zip(spans, spans[1:])]
                    assert max(gaps) < 50 * 912, gaps
                    assert all(abs(delta - 4 * 912) <= 128 for delta in gaps[1:-1]), gaps
                    print(f"Eight early DAC updates, longest hold {max(gaps) / 14_318.18:.2f} ms", flush=True)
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
                        assert remote.registers()["a"] & 0xfc == tones + pcm
                        if previous is not None:
                            then, old_phases, old_steps = previous
                            elapsed = (now - then) & 0xffffffff
                            if elapsed > 4 * 912 + 128:
                                observed.append((elapsed, old_steps, steps))
                                if early_audio:
                                    field_boundary = elapsed > 24 * 912
                                    if field_boundary:
                                        # The previous field has generated 19
                                        # slots beyond the last scene DAC write.
                                        # Its parity still controls the gap here.
                                        parity = remote.read(labels["tiny_wobble_delay"], 1)[0] & 1
                                        slots = 19 + 8 + parity + 1
                                    else:
                                        slots = 3
                                    assert abs(elapsed - slots * 4 * 912) <= 4 * 912, (elapsed, slots)
                                else:
                                    slots = round(elapsed / (4 * 912))
                                for phase, old_phase, step, old_step in zip(phases, old_phases, steps, old_steps):
                                    if step and old_step:
                                        assert phase == (old_phase + (slots - 1) * old_step + step) & 0xffff, (
                                            elapsed, slots, phase, old_phase, step, old_step
                                        )
                                        gaps += 1
                                        if early_audio:
                                            if field_boundary:
                                                field_gaps += 1
                                            else:
                                                window_gaps += 1
                        previous = now, phases, steps
                        enough_gaps = field_gaps and window_gaps if early_audio else gaps >= 2
                        if enough_gaps:
                            break
                    assert gaps, ("no active tone checked across a raster gap", observed)
                    if early_audio:
                        assert field_gaps and window_gaps, observed
                    print("Triangle/PCM DAC samples and phase across raster gaps verified", flush=True)
                remaining = int.from_bytes(remote.read(0x283b, 2), "big")
                assert 5900 < remaining < 6048, remaining
                if full_score:
                    start = ticks(remote)
                    until("tiny_ebdt_song_loop")
                    elapsed = (ticks(remote) - start) & 0xffffffff
                    seconds = elapsed / 14_318_180
                    assert 117 < seconds < 123, seconds
                    remote.until(labels["tiny_wobble_scan_done"])
                    remaining = int.from_bytes(remote.read(0x283b, 2), "big")
                    assert remaining == 6047, remaining
                    print(f"Complete EBDT score reached its loop after {seconds:.2f} s", flush=True)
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
        press("1")
        until("tiny_game_waiting")
        crop, footer = verify("BEGINNING")
        before = capture_position()
        press("0", held_tag="BEGINNING")
        transition = check_loading(crop, before, footer)
        until("tiny_game_waiting")
        crop, footer = verify("ENTRY")
        if trace is not None:
            for _ in range(4):
                remote.until(labels["tiny_wobble_scan_done"])
            check_loading_transition(trace, transition, footer)
            check_raster(trace, crop, footer)
            print("Loading transitions verified across all fields", flush=True)

        def scroll(key, top, previous, tag="ENTRY", scene_first=0):
            first = trace.stat().st_size // TRACE_FIELD_BYTES if trace is not None else None
            press(key)
            until("tiny_game_waiting")
            until("tiny_wobble_scan_done")
            crop, current = verify(tag, top)
            if trace is not None:
                for _ in range(3):
                    remote.until(labels["tiny_wobble_scan_done"])
                check_raster(trace, crop, current, since=first, previous=previous, scene_first=scene_first)
            return current

        footer = scroll("\n", 1, footer)
        footer = scroll("^", 0, footer)
        entry = story["ENTRY"]
        entry_lines = [entry["text"], *(f"[{i}] {text}" for i, (_, text) in enumerate(entry["options"]))]
        page_top = min(4, max(0, len(text_rows(entry_lines)) - 4))
        footer = scroll(" ", page_top, footer)
        footer = scroll("\b", 0, footer)
        print("ENTRY both scroll directions verified across all fields", flush=True)
        if terminal:
            before = capture_position()
            press("0")
            transition = check_loading(crop, before, footer)
            until("tiny_game_waiting")
            _, footer = verify("DROP")
            if trace is not None:
                for _ in range(4):
                    remote.until(labels["tiny_wobble_scan_done"])
                check_loading_transition(trace, transition, footer)
            press("\r")
            until("tiny_game_waiting")
            until("tiny_wobble_scan_done")
            verify("DROP", message="Você morreu :(" if language == "pt-BR" else "You're DEAD :(")
            press("\r")
        else:
            for key, tag in zip("101110020", (
                "BACKPACK", "LIGHT", "RIGHT", "EXAMINE", "DAGGER", "REVIEW", "HAPPEN", "STONE", "CORPSE"
            )):
                before = capture_position()
                press(key)
                transition = check_loading(crop, before, footer)
                until("tiny_game_waiting")
                crop, footer = verify(tag)
                if trace is not None:
                    for _ in range(4):
                        remote.until(labels["tiny_wobble_scan_done"])
                    check_loading_transition(trace, transition, footer)
                if trace is not None and tag == "REVIEW":
                    # REVIEW exposes the existing Wobblemode phase edge
                    # on the first scanline. Check all footer pixels and
                    # both phases from the second illustration scanline.
                    check_raster(trace, crop, footer, scene_first=1)
                    footer = scroll("\n", 1, footer, tag=tag, scene_first=1)
                    footer = scroll("^", 0, footer, tag=tag, scene_first=1)
                    print("REVIEW scroll and right border verified", flush=True)
            press("Q")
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

    result = dict(status="XROAR_PASS", events=events, footer_ram_verified=True, digital_raster_verified=trace is not None, restored_basic=True)
    (output / "wobble-console-xroar-smoke.json").write_text(json.dumps(result, indent=2) + "\n")
    print("Tiny Adventure Wobblemode/PMODE4 XRoar smoke: PASS (navigation, glyph RAM, BASIC restore)")


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--assets", type=Path, default=ROOT / "tiny_adventure/assets")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--language", choices=["en", "pt-BR"], default="en")
    parser.add_argument("--terminal", action="store_true", help="exit by Enter on the DROP ending")
    parser.add_argument("--full-score", action="store_true", help="wait for the complete EBDT loop")
    parser.add_argument("--raster-trace", type=Path, help="capture with the patched XRoar selected by XROAR")
    args = parser.parse_args()
    build = args.build.resolve()
    output = (args.output or build / "xroar-console-smoke").resolve()
    trace = args.raster_trace.resolve() if args.raster_trace else None
    run(build, args.assets.resolve(), output, trace, args.language, args.terminal, args.full_score)


if __name__ == "__main__":
    main()
