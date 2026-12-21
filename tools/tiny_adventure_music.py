"""Pack the supplied single-pattern Vortex text for the EBDT-derived mixer."""

import math
import re
from collections import Counter, defaultdict
from itertools import groupby
from runpy import run_path
from pathlib import Path
import sys

# Four NTSC horizontal periods, 57 CPU clocks each, per DAC update.
SAMPLE_HZ = 14_318_180 / (16 * 57 * 4)


def compile_score(path: Path) -> str:
    header, pattern = path.read_text().split("[Pattern0]\n")
    if not {"Speed=6", "PlayOrder=L0"} <= set(header.splitlines()):
        raise ValueError("expected a speed-6, single-pattern loop")
    rows = [line.split("|")[2:] for line in pattern.splitlines() if line]
    if len(rows) != 32 or any(len(row) != 3 for row in rows):
        raise ValueError("expected three channels and 32 rows")

    pitches = [0]
    events = []
    for index, row in enumerate(rows):
        event = []
        for column, channel in enumerate(row):
            note, sample, effect = channel.split()
            if effect != "...." or (index % 2 and (note, sample) != ("---", "....")):
                raise ValueError(f"unsupported channel event: {channel}")
            if (note, sample) == ("---", "3...") and column == 2:
                event.append(255)  # EBDT LFSR percussion
            elif (note, sample) == ("---", "...."):
                event.append(0)
            elif re.fullmatch(r"[A-G][#-][0-7]", note) and sample in ("1...", "2..."):
                semitone = "C D EF G A B".index(note[0]) + (note[1] == "#")
                # Scientific pitch notation, with C-4 as middle C.
                midi = 12 + 12 * int(note[2]) + semitone
                step = round(65536 * 440 * 2 ** ((midi - 69) / 12) / SAMPLE_HZ)
                if step not in pitches:
                    pitches.append(step)
                event.append(2 * pitches.index(step))
            else:
                raise ValueError(f"unsupported channel event: {channel}")
        if index % 2 == 0:
            events.append(".byte " + ",".join(map(str, [12, *event])))

    return "\n".join([
        "tiny_music_pitch:", ".short " + ",".join(map(str, pitches)),
        "tiny_music_score:", *events, "tiny_music_end:", "",
    ])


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


def bowed_voice_frames(midi, source):
    """Reduce a polyphonic MIDI to three held voices at the score's 50 Hz clock."""
    division, end, events = source["midi_events"](midi)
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
    for tick, messages in groupby(events, key=lambda event: event[0]):
        advance(tick, pitches)
        for _, status, data in messages:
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
    return frames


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


def compile_ebdt_score(repo: Path, *, fast: bool = False, midi_path: Path | None = None) -> str:
    """Pack every 50 Hz MIDI frame using EBDT's own CoCo transcription."""
    source = run_path(str(repo / "CoCo/port/midi_sg24.py"))
    midi = (midi_path or repo / "music/Em_Busca_dos_Tesouros_2019.mid").read_bytes()
    frames = bowed_voice_frames(midi, source) if midi_path else list(source["midi_frames"](midi, percussion_pcm=True))
    if not 0 < len(frames) <= 65535:
        raise ValueError("EBDT score does not fit the frame counter")
    steps = sorted({step for frame in frames for step in frame[:3]})
    if len(steps) > 256:
        raise ValueError("EBDT score does not fit the pitch table")
    indices = {step: index for index, step in enumerate(steps)}
    pitch = [round(step * source["SAMPLE_RATE"] / SAMPLE_HZ) for step in steps]
    if fast:
        pitch = [value for step in pitch for value in (step, round(step * 3 / 4))]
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
    if midi_path:
        # The mixer keeps the same raster timings with all PCM pointers
        # resolving to one zero-filled table.
        output.extend((".set tiny_ebdt_no_percussion, 1", "tiny_ebdt_fechado:", "tiny_ebdt_aberto:"))
        tables = {"silencio": bytes(256 + 27), "triangle": violin_wave()}
    else:
        sys.path.insert(0, str(repo))
        try:
            audio = run_path(str(repo / "CoCo/port/musica_avaliacao.py"))
        finally:
            sys.path.pop(0)
        tables = {"triangle": audio["waveform_tables"]()["triangular"]}
        positions = [round(i * source["SAMPLE_RATE"] / SAMPLE_HZ) for i in range(256 + 27)]
        for name, samples in audio["percussion_samples"]().items():
            tables[name] = bytes(samples[i] if i < len(samples) else 0 for i in positions)
    for name, data in tables.items():
        output.append(f"tiny_ebdt_{name}:")
        for at in range(0, len(data), 24):
            output.append(".byte " + ",".join(map(str, data[at:at + 24])))
    return "\n".join([*output, ""])
