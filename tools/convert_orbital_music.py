#!/usr/bin/env python3
"""Arrange the supplied Mars MIDI for the CoCo DAC's two menu voices."""

import argparse
from collections import Counter
from itertools import groupby
from pathlib import Path
from runpy import run_path

from tiny_adventure_music import pack_voice, unpack_voice

ROOT = Path(__file__).resolve().parents[1]
MIDI = ROOT / 'examples/sprites/Mars-The-Bringer-Of-War.mid'
SCORE = ROOT / 'examples/orbital-patrol/generated/mars.bin'
FRAME_HZ = 15
SAMPLE_HZ = 894886 / 176


def arrange(midi, read_events):
    division, ending, events = read_events(midi)
    active = [Counter() for _ in range(16)]
    tempo, elapsed, previous = 500_000, 0, 0
    frames = []
    chord = (None, None)
    brass_entry = next((tick for tick, status, data in events if status == 0x91 and data[1]), ending)

    def advance(tick):
        nonlocal elapsed, previous
        elapsed += tempo * (tick - previous)
        previous = tick
        denominator = division * 1_000_000
        target = (elapsed * FRAME_HZ + denominator // 2) // denominator
        frames.extend([chord] * (target - len(frames)))

    for tick, group in groupby(events, key=lambda event: event[0]):
        advance(tick)
        for _, status, data in group:
            if status == 0xff:
                tempo = int.from_bytes(data, 'big')
            elif status >> 4 in (8, 9):
                notes = active[status & 15]
                note, velocity = data
                if status >> 4 == 9 and velocity:
                    notes[note] += 1
                elif notes[note] > 1:
                    notes[note] -= 1
                else:
                    notes.pop(note, None)
        # The MIDI starts with the timpani ostinato on channel 10. Let
        # basses carry it when that track is resting. Keep a distinct lead.
        bass = next((min(active[channel]) for channel in (10, 5, 7, 8, 0)
                     if active[channel]), None)
        lead = next((max(active[channel]) for channel in (1, 2, 4, 6, 3, 8)
                     if active[channel]), None)
        if tick < brass_entry and active[0]:
            # The opening is the string ostinato in octaves. Keep its
            # upper register alongside the low timpani rather than waiting
            # for the first horn phrase before using the second voice.
            lead = max(active[0])
        chord = bass, lead if lead != bass else None
    advance(ending)
    return frames


def pack_score(frames):
    streams = []
    for voice in zip(*frames, strict=True):
        # Same duration + big-endian phase increment commands and 256-byte
        # backward-copy window as Goblin. A zero duration terminates a voice.
        raw = bytearray()
        for note, group in groupby(voice):
            rows = sum(1 for _ in group)
            step = 0 if note is None else round(65536 * 440 * 2 ** ((note - 69) / 12) / SAMPLE_HZ)
            while rows:
                count = min(rows, 255)
                raw.extend(bytes([count]) + step.to_bytes(2, 'big'))
                rows -= count
        raw.append(0)
        stream = pack_voice(bytes(raw))
        assert unpack_voice(stream) == raw
        streams.append(stream)
    return len(streams[0]).to_bytes(2, 'big') + b''.join(streams)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--midi', type=Path, default=MIDI)
    parser.add_argument('--output', type=Path, default=SCORE)
    parser.add_argument('--ebdt', type=Path, default=ROOT.parent / 'ebdt')
    args = parser.parse_args()
    read_events = run_path(str(args.ebdt / 'CoCo/port/midi_sg24.py'))['midi_events']
    frames = arrange(args.midi.read_bytes(), read_events)
    score = pack_score(frames)
    args.output.write_bytes(score)
    print(f'{len(frames)} frames ({len(frames)/FRAME_HZ:.1f} s), {len(score)} packed bytes')


if __name__ == '__main__':
    main()
