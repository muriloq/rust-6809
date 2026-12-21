"""Pack the supplied MIDI score for Goblin’s EBDT-derived mixer."""

import math
import random
from heapq import merge
from collections import Counter, defaultdict
from itertools import groupby
from runpy import run_path
from pathlib import Path

# Four NTSC horizontal periods, 57 CPU clocks each, per DAC update.
SCANLINE_HZ = 14_318_180 / (16 * 57)
SAMPLE_HZ = SCANLINE_HZ / 4
SNARE_ROWS = (2, 6, 10, 14, 18, 22, 26, 30)
PCM_SAMPLES = 256
# The footer can look up to 27 samples beyond the saturating scene cursor.
PCM_PADDING = 27
SNARE_HOLD_FRAMES = math.ceil(50 * PCM_SAMPLES / SAMPLE_HZ)


def pack_voice(data: bytes) -> bytes:
    """Encode one voice as literal runs and backward copies in a 256-byte window."""
    previous = defaultdict(list)
    output = bytearray()
    literals = bytearray()
    at = 0
    while at < len(data):
        length = distance = 0
        for source in reversed(previous[data[at:at + 3]]):
            if at - source > 256:
                break
            limit = min(130, len(data) - at)
            size = 3
            while size < limit and data[source + size] == data[at + size]:
                size += 1
            if size > length:
                length, distance = size, at - source
            if size == limit:
                break
        if length >= 3:
            if literals:
                output.extend(bytes([len(literals) - 1]) + literals)
                literals.clear()
            output.extend((128 + length - 3, distance & 255))
        else:
            length = 1
            literals.append(data[at])
            if len(literals) == 128:
                output.extend(bytes([127]) + literals)
                literals.clear()
        for offset in range(at, at + length):
            previous[data[offset:offset + 3]].append(offset)
        at += length
    if literals:
        output.extend(bytes([len(literals) - 1]) + literals)
    return bytes(output)


def unpack_voice(data: bytes) -> bytes:
    """Independent host readback of the format consumed by the 6809."""
    output = bytearray()
    at = 0
    while at < len(data):
        command = data[at]
        at += 1
        if command < 128:
            size = command + 1
            if at + size > len(data):
                raise ValueError("truncated music literal")
            output.extend(data[at:at + size])
            at += size
        else:
            distance = data[at] or 256
            if distance > len(output):
                raise ValueError("music back reference before output")
            at += 1
            for _ in range(command - 128 + 3):
                output.append(output[-distance])
    return bytes(output)


def bowed_voice_frames(midi, source, *, add_snare):
    """Reduce a polyphonic MIDI to three held voices at the score's 50 Hz clock."""
    division, end, events = source["midi_events"](midi)
    # The supplied MIDI has a four-quarter-note lead-in. A tracker row
    # spans a sixteenth note, including rows with no MIDI note onset.
    cue_ticks = set()
    if add_snare:
        if division % 4:
            raise ValueError("snare rows must align to MIDI ticks")
        row_ticks = division // 4
        phrase_ticks = 32 * row_ticks
        lead_in_ticks = 16 * row_ticks
        cue_ticks = {
            phrase + row * row_ticks
            for phrase in range(lead_in_ticks, end, phrase_ticks)
            for row in SNARE_ROWS
            if phrase + row * row_ticks < end
        }
    cue_frames = []
    active = Counter()
    voices = [None] * 3
    frames = []
    elapsed = last_tick = 0
    tempo = 500_000
    denominator = division * 1_000_000

    def advance(tick, pitches):
        nonlocal elapsed, last_tick
        elapsed += (tick - last_tick) * tempo
        target = (elapsed * 50 + denominator // 2) // denominator
        frames.extend([pitches] * (target - len(frames)))
        last_tick = tick

    pitches = (0, 0, 0, 0)
    # Merge cue ticks with real MIDI events so tempo changes and silent rows
    # use the same frame conversion as the pitched voices.
    tick_of = lambda event: event[0]
    cue_events = [(tick, None, b"") for tick in sorted(cue_ticks)]
    for tick, messages in groupby(merge(events, cue_events, key=tick_of), key=tick_of):
        advance(tick, pitches)
        for _, status, data in messages:
            if status is None:
                cue_frames.append(len(frames))
                continue
            if status == 0xff:
                tempo = int.from_bytes(data, "big")
                continue
            channel = status & 15
            if channel == 9 or status >> 4 not in (8, 9):
                continue
            key = channel, data[0]
            if status >> 4 == 9 and data[1]:
                active[key] += 1
            elif active[key]:
                active[key] -= 1

        notes = sorted({note for (_, note), count in active.items() if count})
        # Keep melody, bass and one inner voice; retain the DAC voice
        # assignment of sustained notes as the chord changes.
        selected = [notes[-1], notes[0], notes[-2]] if len(notes) > 3 else notes
        voices = [note if note in selected else None for note in voices]
        for note in selected:
            if note not in voices:
                voices[voices.index(None)] = note
        # Fold the highest notes one octave into the DAC's usable band.
        pitches = tuple(
            source["phase_step"](note - 12 if note > 91 else note) if note is not None else 0
            for note in voices
        ) + (0,)
    advance(end, pitches)
    last_end = 0
    for frame in cue_frames:
        stop = frame + SNARE_HOLD_FRAMES
        if frame <= last_end or stop > len(frames):
            raise ValueError("snare cues need at least one silent selector frame between hits")
        for at in range(frame, stop):
            frames[at] = (*frames[at][:3], 1)
        last_end = stop
    return frames, cue_frames


def violin_wave():
    """One bowed-string-like cycle, with a zero sample for idle voices."""
    harmonics = (1.0, .55, .28, .18, .13)
    cycle = [
        sum(level * math.sin(math.tau * harmonic * i / 256)
            for harmonic, level in enumerate(harmonics, 1))
        for i in range(256)
    ]
    start = min(range(256), key=cycle.__getitem__)
    bottom, peak = cycle[start], max(cycle)
    period = bytes(4 * round(16 * (cycle[(start + i) % 256] - bottom) / (peak - bottom))
                   for i in range(256))
    return period[128:] + period[:128]


def snare_pcm():
    """A short noise burst with a damped drum body, in unsigned DAC steps."""
    rng = random.Random(6809)
    previous = 0.0
    samples = []
    for index in range(PCM_SAMPLES):
        seconds = index / SAMPLE_HZ
        noise = rng.uniform(-1, 1)
        high_pass = (noise - previous) * 0.5
        previous = noise
        body = math.sin(math.tau * 185 * seconds) * math.exp(-seconds / .009)
        envelope = math.exp(-seconds / .015) * (1 - index / (PCM_SAMPLES - 1))
        level = envelope * (8 + 6 * high_pass) + 2 * body * (1 - index / (PCM_SAMPLES - 1))
        # Three bowed voices peak at 192, leaving up to 60 for percussion.
        samples.append(4 * max(0, min(15, round(level))))
    return bytes(samples) + bytes(PCM_PADDING)


def triangle_wave():
    """The same 0–64 DAC range, phase origin and table rotation as violin_wave."""
    period = bytes(4 * round(min(i, 256 - i) / 8) for i in range(256))
    return period[128:] + period[:128]


def scanline_copy_program(sample_at, *, skip_final_source_step=False):
    lines = [".macro probe_scroll_copy"]
    index = 1
    for row in range(4):
        lines.append(f" probe_copy_setup {row * 2}, ${0x2260 + 320 * row:04x}, {sample_at(index)}")
        index += 1
        for within_row in range(32):
            last = ",1" if skip_final_source_step and within_row == 31 else ""
            lines.append(f" probe_copy_line {sample_at(index + within_row)}{last}")
        index += 32
    return [
        *lines,
        ".endm",
        f".set probe_restore_sample, {sample_at(index)}",
        f".set probe_after_copy, {index + 1}",
    ]


def scanline_tone(waveform):
    """A 32-scanline period, premixed on the host at six-bit DAC precision."""
    table = (triangle_wave if waveform == "triangle" else violin_wave)()
    # The index at which the existing 6809 mixer sees phase zero is 128.
    samples = bytes(92 + table[(128 + 8 * line) & 255] for line in range(192))
    lines = [
        *scanline_copy_program(samples.__getitem__),
        f".set probe_lead_sample, {samples[-1]}",
        "probe_tone_samples:",
    ]
    for offset in range(0, len(samples), 8):
        lines.append(".byte " + ",".join(f"{sample},0" for sample in samples[offset:offset + 8]))
    return samples, "\n".join([*lines, "probe_tone_end:", ""])


def scanline_phrase(repo: Path, midi_path: Path, waveform):
    """Render the first phrase's lead line at an audible pitch on a small speaker."""
    source = run_path(str(repo / "CoCo/port/midi_sg24.py"))
    frames, cues = bowed_voice_frames(midi_path.read_bytes(), source, add_snare=True)
    # The first snare is half a beat into the phrase, and subsequent cues
    # are one beat apart. Back up half a beat at each phrase boundary.
    half_beat = (cues[1] - cues[0] + 1) // 2
    first, end = cues[0] - half_beat, cues[8] - half_beat
    table = (triangle_wave if waveform == "triangle" else violin_wave)()
    notes = [max(frames[first + field * 5 // 6][:3]) for field in range(math.ceil((end - first) * 6 / 5))]
    offsets, periods, bank = {}, {}, bytearray()
    for note in dict.fromkeys(notes):
        if note:
            # The MIDI starts in the bass register. Moving the lead three
            # octaves up brings its fundamentals into the speaker's range.
            frequency = note * source["SAMPLE_RATE"] * 8 / 65536
            period = round(SCANLINE_HZ / frequency)
            cycle = bytes(60 + 2 * table[128 ^ (sample * 256 // period)] for sample in range(period))
        else:
            cycle = bytes([124])
        offsets[note] = len(bank)
        periods[note] = cycle
        length = len(cycle) + 191
        bank.extend((cycle * math.ceil(length / len(cycle)))[:length])

    windows = []
    last_note, last_sample, phase = None, 124, 0
    for note in notes:
        cycle = periods[note]
        if note != last_note:
            phase = min(range(len(cycle)), key=lambda index: abs(cycle[index] - last_sample))
        windows.append(offsets[note] + phase)
        last_sample = cycle[(phase + 191) % len(cycle)]
        # The DAC holds the last level during blanking. Continue with the
        # next sample in the period, preserving phase across visible fields.
        phase = (phase + 192) % len(cycle)
        last_note = note
    sequence = [(len(list(run)), offset) for offset, run in groupby(windows)]
    lines = [
        *scanline_copy_program(lambda line: line * 2, skip_final_source_step=True),
        "probe_phrase_sequence:",
    ]
    for fields, offset in sequence:
        lines.extend((f".byte {fields}", f".word probe_tone_samples+{2 * offset}"))
    lines.extend((".byte 0", "probe_tone_samples:"))
    for offset in range(0, len(bank), 8):
        lines.append(".byte " + ",".join(f"{sample},0" for sample in bank[offset:offset + 8]))
    lines.extend(("probe_tone_end:", ""))
    return bytes(bank), sequence, "\n".join(lines)


def compile_ebdt_score(repo: Path, midi_path: Path, *, add_snare: bool, waveform="bowed-string"):
    """Pack every 50 Hz MIDI frame using EBDT's own CoCo transcription."""
    source = run_path(str(repo / "CoCo/port/midi_sg24.py"))
    midi = midi_path.read_bytes()
    frames, cue_frames = bowed_voice_frames(midi, source, add_snare=add_snare)
    if not 0 < len(frames) <= 65535:
        raise ValueError("EBDT score does not fit the frame counter")
    steps = sorted({step for frame in frames for step in frame[:3]})
    if len(steps) > 256:
        raise ValueError("EBDT score does not fit the pitch table")
    indices = {step: index for index, step in enumerate(steps)}
    pitch = [round(step * source["SAMPLE_RATE"] / SAMPLE_HZ) for step in steps]
    output = [
        f".set tiny_ebdt_frame_count, {len(frames)}",
        "tiny_music_pitch:",
        ".short " + ",".join(map(str, pitch)),
    ]
    for voice, track in enumerate(zip(*frames)):
        raw = bytes(track if voice == 3 else map(indices.__getitem__, track))
        packed = pack_voice(raw)
        assert unpack_voice(packed) == raw
        output.append(f"tiny_ebdt_voice_{voice}:")
        for at in range(0, len(packed), 24):
            output.append(".byte " + ",".join(map(str, packed[at:at + 24])))
    output.append("tiny_ebdt_aberto:")  # Open percussion is unused in Goblin.
    tables = {"silencio": bytes(PCM_SAMPLES + PCM_PADDING)}
    if not cue_frames:
        output.append("tiny_ebdt_fechado:")
    else:
        tables["fechado"] = snare_pcm()
    tables["triangle"] = (triangle_wave if waveform == "triangle" else violin_wave)()
    for name, data in tables.items():
        output.append(f"tiny_ebdt_{name}:")
        for at in range(0, len(data), 24):
            output.append(".byte " + ",".join(map(str, data[at:at + 24])))
    return "\n".join([*output, ""]), cue_frames
