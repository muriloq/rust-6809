#!/usr/bin/env python3
"""Convert the Mars opening into four tone voices and a PCM timpani lane."""

from collections import Counter
from fractions import Fraction
from itertools import groupby
from math import exp, sin, tau
from pathlib import Path
from runpy import run_path

ROOT = Path(__file__).resolve().parents[1]
MIDI = ROOT / 'examples/orbital-patrol/assets/Mars-The-Bringer-Of-War.mid'
OUTPUT = ROOT / 'examples/orbital-patrol/generated/mars-triangles.bin'
TIMPANI_OUTPUT = OUTPUT.with_name('mars-timpani.bin')
TIMPANI_SAMPLE_SIZE = 56
TIMPANI_AMPLITUDE = 24
# MIDI channels are zero-based here. Keep complete five-beat bars within the
# shared cover and game memory budget.
LOOP_BEATS = 210
PARTS = ((2, 3, 4), (1, 6), (0,), (5, 7, 8))
TIMPANI_CHANNEL = 10
ROW_HZ = 15
TEMPO_MULTIPLIER = Fraction(5, 4)
FIELDS_PER_ROW = Fraction(60, ROW_HZ) / TEMPO_MULTIPLIER
SAMPLE_CYCLES = 342
SAMPLE_HZ = 894886 / SAMPLE_CYCLES


def arrange(midi_events):
    division, ending, events = midi_events(MIDI.read_bytes())
    stop = min(ending, LOOP_BEATS * division)
    denominator = division * 1_000_000
    held = [Counter() for _ in range(16)]
    tempo, previous, elapsed = 500_000, 0, 0
    row = (0,) * len(PARTS)
    score = []
    hits = {}

    def advance(tick):
        nonlocal previous, elapsed
        elapsed += (tick - previous) * tempo
        previous = tick
        end = (elapsed * ROW_HZ + denominator // 2) // denominator
        score.extend([row] * (end - len(score)))

    for tick, group in groupby(events, key=lambda event: event[0]):
        if tick >= stop:
            break
        advance(tick)
        for _, tag, data in group:
            if tag == 0xff:
                tempo = int.from_bytes(data, 'big')
            elif tag >> 4 in (8, 9):
                note, velocity = data
                channel = tag & 15
                attack = tag >> 4 == 9 and velocity
                if channel == TIMPANI_CHANNEL:
                    if attack:
                        field = round(Fraction(elapsed * ROW_HZ, denominator) * FIELDS_PER_ROW)
                        hits[field] = max(hits.get(field, (0, 0)), (velocity, note))
                    continue
                notes = held[channel]
                if attack:
                    notes[note] += 1
                elif notes[note] > 1:
                    notes[note] -= 1
                else:
                    notes.pop(note, None)
        row = tuple(select((note for channel in channels for note in held[channel]), default=0)
                    for select, channels in zip((max, max, max, min), PARTS, strict=True))
    advance(stop)
    fields = round(len(score) * FIELDS_PER_ROW)
    return score, {field: note for field, (_, note) in hits.items() if field < fields}, fields


def timpani_pcm():
    fundamental = 440 * 2 ** ((43-69)/12)
    return bytes(round(TIMPANI_AMPLITUDE * sin(tau*fundamental*i/SAMPLE_HZ) * exp(-i/23)
                       * min(i/3,1,(TIMPANI_SAMPLE_SIZE-1-i)/8)) & 255
                 for i in range(TIMPANI_SAMPLE_SIZE))


def packed_timpani(hits, fields):
    notes = sorted(set(hits.values()))
    assert 0 < len(notes) <= 7 and max(hits) < fields
    ids = {note:i for i,note in enumerate(notes,1)}
    rows = bytearray()
    starts = sorted({0,*hits})
    for start,stop in zip(starts,[*starts[1:],fields]):
        remaining = stop-start
        note = ids[hits[start]] if start in hits else 0
        while remaining:
            duration = min(31,remaining)
            rows.append(duration*8+note)
            remaining -= duration
            note = 0
    rows.append(0)
    # The mixer reads a single PCM strike at a note-specific 8.8 speed.
    steps = [round(256*2**((note-43)/12)) for note in notes]
    return b''.join(step.to_bytes(2,'big') for step in [*steps,*([0]*(7-len(steps)))]) + timpani_pcm() + rows


def packed(score):
    runs = []
    for voice in zip(*score, strict=True):
        part = []
        rows = 0
        boundary = 0
        for note, same in groupby(voice):
            rows += sum(1 for _ in same)
            # Round from the same score origin for every voice so the
            # fractional number of fields per row never drifts.
            end = round(rows * FIELDS_PER_ROW)
            fields = end - boundary
            boundary = end
            while fields:
                count = min(255, fields)
                part.append((count, note))
                fields -= count
        assert any(note for _, note in part)
        runs.append(part)
    index = {pair: i for i, pair in enumerate(dict.fromkeys(
        [(0, 0), *(pair for voice in runs for pair in voice)]))}
    assert len(index) <= 256
    notes = sorted({note for _,note in index})
    pitches = {note: i for i,note in enumerate(notes)}
    dictionary = bytes(value for duration,note in index for value in (duration,pitches[note]))
    steps = [0] + [round(65536 * 440 * 2 ** ((note - 69) / 12) / SAMPLE_HZ) for note in notes[1:]]
    assert max(steps) < 32768, 'a note exceeds the DAC Nyquist frequency'
    table = b''.join(step.to_bytes(2, 'big') for step in steps)
    pointers = bytearray()
    stream = bytearray()
    for voice in runs:
        origin = (2*len(runs) + 2 + len(dictionary) + len(table) + len(stream)).to_bytes(2, 'big')
        pointers.extend(origin)
        stream.extend(index[pair] for pair in voice)
        stream.extend(b'\0' + origin)
    step_offset = 2*len(runs)+2+len(dictionary)
    return pointers + step_offset.to_bytes(2,'big') + dictionary + table + stream


if __name__ == '__main__':
    events = run_path(str(ROOT.parent / 'ebdt/CoCo/port/midi_sg24.py'))['midi_events']
    score, hits, fields = arrange(events)
    TIMPANI_OUTPUT.write_bytes(packed_timpani(hits,fields))
    data = packed(score)
    OUTPUT.write_bytes(data)
    print(f'{fields / 60:.1f} seconds, {len(data)} bytes, four tones plus {len(hits)} timpani hits')
