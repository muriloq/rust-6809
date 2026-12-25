#!/usr/bin/env python3
"""Convert the Mars drumline into three lanes of sampled percussion."""

import argparse
from math import exp, sin, tau
from pathlib import Path
from random import Random
from runpy import run_path

ROOT = Path(__file__).resolve().parents[1]
MIDI = ROOT / 'examples/orbital-patrol/assets/mars-drumline.mid'
GENERATED = ROOT / 'examples/orbital-patrol/generated'
SCORE = GENERATED / 'mars.bin'
PCM = GENERATED / 'mars-pcm.bin'
FRAME_HZ = 30
SAMPLE_CYCLES = 285
SAMPLE_HZ = 894886 / SAMPLE_CYCLES


def instrument(note):
    if note <= 60:
        return 0, 1
    if note == 62:
        return 0, 2
    if note <= 64:
        return 1, 3 if note == 63 else 4
    if note <= 70:
        return 1, 5 if note <= 67 else 6
    return 2, 7


def arrange(midi, read_events):
    division, ending, events = read_events(midi)
    tempo, elapsed, previous = 500_000, 0, 0
    denominator = division * 1_000_000
    hits = {}
    for tick, status, data in events:
        elapsed += (tick - previous) * tempo
        previous = tick
        if status == 0xff:
            tempo = int.from_bytes(data, 'big')
        elif status == 0x99 and data[1]:
            frame = (elapsed * FRAME_HZ + denominator // 2) // denominator
            lane, sample = instrument(data[0])
            row = hits.setdefault(frame, [(0, 0)] * 3)
            row[lane] = max(row[lane], (data[1], sample))
    elapsed += (ending - previous) * tempo
    end = (elapsed * FRAME_HZ + denominator // 2) // denominator
    hits.setdefault(0, [(0, 0)] * 3)
    rows = list(sorted(hits))
    commands = []
    for start, stop in zip(rows, rows[1:] + [end]):
        drums = sum(sample << (3 * lane) for lane, (_, sample) in enumerate(hits[start]))
        count = max(1, stop - start)
        while count:
            wait = min(count, 127)
            commands.append((wait << 9) | drums)
            drums = 0
            count -= wait
    # The byte stream indexes a shared dictionary of big-endian rows.
    # Using byte offsets lets the 6809 look up a row without multiplication.
    dictionary = {value: 2*i for i, value in enumerate(dict.fromkeys([0, *commands]))}
    if len(dictionary) > 128:
        raise ValueError('the drum track contains too many distinct rows')
    table = b''.join(value.to_bytes(2, 'big') for value in dictionary).ljust(256, b'\0')
    return table + bytes(dictionary[value] for value in [*commands, 0]), end


def waveform(sample):
    # Each sampled instrument starts with an accent and decays to the DAC
    # midpoint. Playback only reads these samples. Values 128+ mark silence.
    if sample == 0:
        return bytes([0x80]) * 128
    freq, decay, noise = [(0,0,0),(66,3.5,.11),(109,4,.12),(166,4,.22),
                          (205,4.8,.62),(268,4.3,.35),(354,5.1,.6),(440,6.9,1)][sample]
    rng = Random(sample)
    data = []
    for i in range(112):
        t = i / 112
        phase = tau * freq * (i / SAMPLE_HZ) * (1 - .32 * t)
        tone = sin(phase) * .8 + .2 * sin(phase * 2.15)
        mix = tone * (1-noise) + rng.uniform(-1,1) * noise
        gain = min(1, i / 2) * exp(-decay*t) * (1-t)
        data.append(10 + round(10 * mix * gain))
    return bytes(data + [0x80] * 16)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--midi', type=Path, default=MIDI)
    parser.add_argument('--output', type=Path, default=SCORE)
    parser.add_argument('--pcm-output', type=Path, default=PCM)
    parser.add_argument('--ebdt', type=Path, default=ROOT.parent / 'ebdt')
    args = parser.parse_args()
    read_events = run_path(str(args.ebdt / 'CoCo/port/midi_sg24.py'))['midi_events']
    score, frames = arrange(args.midi.read_bytes(), read_events)
    args.output.write_bytes(score)
    args.pcm_output.write_bytes(b''.join(waveform(sample) for sample in range(8)))
    print(f'{frames} frames ({frames/FRAME_HZ:.1f} s), {len(score)} sequencer bytes')


if __name__ == '__main__':
    main()
