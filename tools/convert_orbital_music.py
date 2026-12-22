#!/usr/bin/env python3
"""Pack the alternate Mars MIDI as a melody and two pitched PCM one-shots."""

import argparse
from collections import Counter
from itertools import groupby
from math import exp, sin, tau
from pathlib import Path
from runpy import run_path

from tiny_adventure_music import pack_voice, unpack_voice

ROOT = Path(__file__).resolve().parents[1]
MIDI = ROOT / 'examples/sprites/mars-the-bringer-of-war-gustav-holst-mars.mid'
GENERATED = ROOT / 'examples/orbital-patrol/generated'
SCORE = GENERATED / 'mars.bin'
FRAME_HZ = 15
SAMPLE_CYCLES = 209
SAMPLE_HZ = 894886 / SAMPLE_CYCLES
PCM_CYCLES = 8


def arrange(midi, read_events):
    division, ending, events = read_events(midi)
    active = [Counter() for _ in range(16)]
    attacks = [{} for _ in active]
    tempo, elapsed, previous = 500_000, 0, 0
    frames = []
    chord = (None, None, None)

    def advance(tick):
        nonlocal elapsed, previous
        elapsed += tempo * (tick - previous)
        previous = tick
        denominator = division * 1_000_000
        target = (elapsed * FRAME_HZ + denominator // 2) // denominator
        frames.extend([chord] * (target - len(frames)))

    def lowest(channels):
        for channel in channels:
            if active[channel]:
                note = min(active[channel])
                return note, channel, attacks[channel][note]
        return None

    for tick, group in groupby(events, key=lambda event: event[0]):
        advance(tick)
        for _, status, data in group:
            if status == 0xff:
                tempo = int.from_bytes(data, 'big')
            elif status >> 4 in (8, 9):
                channel = status & 15
                notes = active[channel]
                note, velocity = data
                if status >> 4 == 9 and velocity:
                    notes[note] += 1
                    attacks[channel][note] = tick
                elif notes[note] > 1:
                    notes[note] -= 1
                else:
                    notes.pop(note, None)
        # MIDI channels 14 and 13 carry acoustic bass and contrabass.
        # The opening also has a separate low pluck on channel 11.
        bass = lowest((14, 13))
        counter = lowest((11, 10) if bass and bass[1] == 13 else (11, 13, 10))
        lead = next((max(active[c]) for c in (3, 0, 6, 7, 1, 4) if active[c]), None)
        chord = bass, counter, lead
    advance(ending)
    return frames


def score_streams(frames, sample_hz):
    streams = []
    for index, voice in enumerate(zip(*frames, strict=True)):
        raw = bytearray()
        for event, group in groupby(voice):
            rows = sum(1 for _ in group)
            pcm = index < 2
            note = event[0] if pcm and event else event
            scale = PCM_CYCLES if pcm else 1
            step = 0 if note is None else round(65536 * 440 * 2 ** ((note - 69) / 12) / (sample_hz * scale))
            while rows:
                count = min(rows, 255)
                raw.extend(bytes([count]) + step.to_bytes(2, 'big'))
                rows -= count
        raw.append(0)
        streams.append(bytes(raw))
    return streams


def bundle(streams):
    return b''.join(len(stream).to_bytes(2, 'big') for stream in streams[:2]) + b''.join(streams)


def pack_score(frames):
    uncompressed = score_streams(frames, SAMPLE_HZ)
    streams = [pack_voice(voice) for voice in uncompressed]
    assert [unpack_voice(voice) for voice in streams] == uncompressed
    return bundle(streams)


def pcm_sample(brightness, decay):
    """A plucked attack in 6-bit DAC units, framed as a one-shot PCM sample."""
    result = bytearray()
    for i in range(256):
        t = i / 255
        phase = tau * PCM_CYCLES * t
        wave = sin(phase) + brightness * sin(2 * phase) + brightness / 3 * sin(3 * phase)
        envelope = min(1, t * 64) * exp(-decay * t) * (1 - t)
        result.append(6 + round(6 * wave * envelope / (1 + brightness * 4 / 3)))
    return bytes(result)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--midi', type=Path, default=MIDI)
    parser.add_argument('--output', type=Path, default=SCORE)
    parser.add_argument('--opening-score', type=Path, default=GENERATED/'opening-score.bin')
    parser.add_argument('--pcm-output', type=Path, default=GENERATED/'mars-pcm.bin')
    parser.add_argument('--ebdt', type=Path, default=ROOT.parent / 'ebdt')
    args = parser.parse_args()
    read_events = run_path(str(args.ebdt / 'CoCo/port/midi_sg24.py'))['midi_events']
    frames = arrange(args.midi.read_bytes(), read_events)
    score = pack_score(frames)
    args.output.write_bytes(score)
    # The opening clocks its sampler every five 57-cycle HS periods.
    # Its native sequencer reads uncompressed commands in bounded time.
    args.opening_score.write_bytes(bundle(score_streams(frames, 894886 / (57 * 5))))
    args.pcm_output.write_bytes(pcm_sample(.28, 1.6) + pcm_sample(.7, 2.3))
    print(f'{len(frames)} frames ({len(frames)/FRAME_HZ:.1f} s), {len(score)} packed score bytes')


if __name__ == '__main__':
    main()
