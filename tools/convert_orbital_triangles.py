#!/usr/bin/env python3
"""Convert the Holst arrangement into four string voices."""

from collections import Counter
from fractions import Fraction
from itertools import groupby
from pathlib import Path
from runpy import run_path

ROOT = Path(__file__).resolve().parents[1]
MIDI = ROOT / 'examples/orbital-patrol/assets/mars-the-bringer-of-war-gustav-holst-mars.mid'
OUTPUT = ROOT / 'examples/orbital-patrol/generated/mars-triangles.bin'
# Violin I, Violin II and viola.
PARTS = ((0, 1, 2), (3, 4, 5), (6, 7, 8))
# Violoncello and Contrabass share a voice. MIDI channel 10 is unused.
BASS_CHANNELS = (10, 11, 12, 13, 14, 15)
UPPER_NOTE = 60
ROW_HZ = 15
TEMPO_MULTIPLIER = Fraction(5, 4)
FIELDS_PER_ROW = Fraction(60, ROW_HZ) / TEMPO_MULTIPLIER
SAMPLE_CYCLES = 342
SAMPLE_HZ = 894886 / SAMPLE_CYCLES


def arrange(midi_events):
    division, ending, events = midi_events(MIDI.read_bytes())
    held = [Counter() for _ in range(16)]
    tempo, previous, elapsed = 500_000, 0, 0
    row = (0,) * (len(PARTS) + 1)
    score = []

    def advance(tick):
        nonlocal previous, elapsed
        elapsed += (tick - previous) * tempo
        previous = tick
        denominator = division * 1_000_000
        end = (elapsed * ROW_HZ + denominator // 2) // denominator
        score.extend([row] * (end - len(score)))

    for tick, group in groupby(events, key=lambda event: event[0]):
        advance(tick)
        for _, tag, data in group:
            if tag == 0xff:
                tempo = int.from_bytes(data, 'big')
            elif tag >> 4 in (8, 9):
                note, velocity = data
                notes = held[tag & 15]
                if tag >> 4 == 9 and velocity:
                    notes[note] += 1
                elif notes[note] > 1:
                    notes[note] -= 1
                else:
                    notes.pop(note, None)
        row = tuple(max((note for channel in channels for note in held[channel]), default=0)
                    for channels in PARTS)
        bass = min((note for channel in BASS_CHANNELS for note in held[channel]), default=0)
        row += (bass,)
    advance(ending)
    return score


def trim_low_register(score):
    """Cut long runs without a note at or above middle C in the upper parts."""
    upper = [i for i, row in enumerate(score) if max(row[:-1]) >= UPPER_NOTE]
    assert upper, 'no upper-register material'
    trimmed = []
    start = previous = upper[0]
    for current in upper[1:]:
        # Keep rests and lower connective notes inside phrases.
        if current - previous > ROW_HZ:
            trimmed.extend(score[start:previous+1])
            trimmed.append((0,) * len(score[0]))
            start = current
        previous = current
    trimmed.extend(score[start:previous+1])
    return trimmed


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
    dictionary = bytes(value for pair in index for value in pair).ljust(512, b'\0')
    notes = {note for _, note in index}
    steps = [0] + [round(65536 * 440 * 2 ** ((note - 69) / 12) / SAMPLE_HZ)
                   if note in notes else 0
                   for note in range(1, 128)]
    assert max(steps) < 32768, 'a note exceeds the DAC Nyquist frequency'
    table = b''.join(step.to_bytes(2, 'big') for step in steps)
    pointers = bytearray()
    stream = bytearray()
    for voice in runs:
        origin = (2*len(runs) + len(dictionary) + len(table) + len(stream)).to_bytes(2, 'big')
        pointers.extend(origin)
        stream.extend(index[pair] for pair in voice)
        stream.extend(b'\0' + origin)
    return pointers + dictionary + table + stream


if __name__ == '__main__':
    events = run_path(str(ROOT.parent / 'ebdt/CoCo/port/midi_sg24.py'))['midi_events']
    score = arrange(events)
    score = trim_low_register(score)
    data = packed(score)
    OUTPUT.write_bytes(data)
    print(f'{round(len(score) * FIELDS_PER_ROW) / 60:.1f} seconds, {len(data)} bytes, four parts')
