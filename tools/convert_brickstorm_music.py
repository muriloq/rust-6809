#!/usr/bin/env python3
"""Reduce the supplied local MIDI to newest-note-only opening playback.

No notes are added. Source tempo changes, rests and pitches are retained at
NTSC field resolution. Percussion is a separate PCM lane. Older simultaneous
notes are omitted.
The opening uses a triangle voice and existing PCM samples; interrupted
notes never resume.
"""
import argparse
import hashlib
import json
from fractions import Fraction
from itertools import groupby
from pathlib import Path
from runpy import run_path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'examples/brickstorm/assets/Movie_Themes_-_2001_-_Also_Sprach_Zarathustra_Richard_Strauss.mid'
OUTPUT = ROOT/'examples/brickstorm/generated/opening-music.bin'
PCM_SOURCE = ROOT/'examples/orbital-patrol/generated/mars-pcm.bin'
FIELD_HZ = Fraction(14_318_180, 16 * 14_934)
SAMPLES_PER_FIELD = 84
SAMPLE_HZ = FIELD_HZ * SAMPLES_PER_FIELD


def arrange(division, ending, events):
    """Return source pitches at field boundaries, respecting stable MIDI order."""
    tempo, previous, elapsed = 500_000, 0, 0
    selected = None
    pitch = None
    frames = []
    percussion = {}
    programs = [0] * 16
    sustain = [False] * 16
    released = False

    def advance(tick):
        nonlocal elapsed, previous
        elapsed += (tick - previous) * tempo
        previous = tick
        boundary = round(Fraction(elapsed, division * 1_000_000) * FIELD_HZ)
        frames.extend([pitch] * (boundary - len(frames)))

    for tick, group in groupby(events, key=lambda event: event[0]):
        advance(tick)
        for _, status, data in group:
            if status == 0xff:
                tempo = int.from_bytes(data, 'big')
                continue
            channel, operation = status & 15, status >> 4
            if operation == 12:
                programs[channel] = data[0]
                continue
            if channel == 9 or programs[channel] == 47:
                if operation == 9 and data[1]:
                    # GM timpani program 48 is a percussion part even though
                    # MIDI encodes it on an ordinary pitched channel.
                    hit = ('cymbal', data[0]) if channel == 9 else ('timpani', data[0])
                    percussion[len(frames)] = hit
                continue
            if operation == 9 and data[1]:
                selected, pitch, released = (channel, data[0]), data[0], False
            elif operation in (8, 9) and selected == (channel, data[0]):
                released = True
                if not sustain[channel]:
                    selected, pitch = None, None
            elif operation == 11:
                control, value = data
                if control == 64:
                    sustain[channel] = value >= 64
                    if selected and selected[0] == channel and released and value < 64:
                        selected, pitch = None, None
                elif control in (120, 123) and selected and selected[0] == channel:
                    selected, pitch = None, None
            elif operation == 14 and data != bytes([0, 64]):
                raise ValueError('Noncentral pitch bend needs explicit conversion support')
    advance(ending)
    return frames, percussion


def pcm_samples(percussion, bank):
    """Retime only samples already present in the local PCM bank."""
    sample_rate = 894886 / 285
    pcm = bytearray([128])  # zero-offset silence sentinel
    offsets = {}
    for kind, note in sorted(set(percussion.values())):
        sample = 7 if kind == 'cymbal' else 2
        source = bank[sample*128:sample*128+112]
        ratio = 1 if kind == 'cymbal' else (440 * 2 ** ((note-69)/12)) / 109
        stride = sample_rate / float(SAMPLE_HZ) * ratio
        offsets[(kind,note)] = len(pcm)
        for index in range(round((len(source)-1) / stride)+1):
            position = min(index*stride,len(source)-1)
            left = int(position);right = min(left+1,len(source)-1)
            value = source[left] + (source[right]-source[left])*(position-left)
            # Reserve headroom for one triangle voice; sum stays in 1..62.
            signed = max(-15,min(15,round((value-10)*2)))
            pcm.append(signed & 255)
        pcm.extend([0,128])
    return bytes(pcm), offsets


def pack(frames, percussion, offsets):
    commands = bytearray()
    runs = []
    start = 0
    boundaries = {0,len(frames),*percussion}
    boundaries.update(index for index in range(1,len(frames)) if frames[index]!=frames[index-1])
    boundaries = sorted(boundaries)
    for start,end in zip(boundaries,boundaries[1:]):
        note = frames[start];count = end-start
        step = 0 if note is None else round(65536 * 440 * 2 ** ((note-69)/12) / float(SAMPLE_HZ))
        if not 0 <= step < 32768:
            raise ValueError('Source pitch exceeds the opening sample Nyquist limit')
        hit = percussion.get(start)
        pcm_offset = offsets[hit] if hit else 0
        runs.append(dict(start_field=start, fields=count, midi_note=note, phase_step=step,
                         percussion=list(hit) if hit else None, pcm_offset=pcm_offset))
        while count:
            duration = min(count,65535)
            commands.extend(duration.to_bytes(2,'big') + step.to_bytes(2,'big') + pcm_offset.to_bytes(2,'big'))
            pcm_offset = 0
            count -= duration
    # A zero duration ends playback. The cover continues silently.
    commands.extend(bytes(6))
    return bytes(commands), runs


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--source', type=Path, default=SOURCE)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    parser.add_argument('--ebdt', type=Path, default=ROOT.parent/'ebdt')
    args = parser.parse_args()
    read_events = run_path(str(args.ebdt/'CoCo/port/midi_sg24.py'))['midi_events']
    frames, percussion = arrange(*read_events(args.source.read_bytes()))
    pcm, offsets = pcm_samples(percussion,PCM_SOURCE.read_bytes())
    data, runs = pack(frames,percussion,offsets)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_bytes(data)
    args.output.with_name('opening-percussion.bin').write_bytes(pcm)
    metadata = dict(source=str(args.source.resolve().relative_to(ROOT)),
                    source_sha256=hashlib.sha256(args.source.read_bytes()).hexdigest(),
                    score_sha256=hashlib.sha256(data).hexdigest(),
                    field_hz=float(FIELD_HZ), samples_per_field=SAMPLES_PER_FIELD,
                    effective_sample_hz=float(SAMPLE_HZ), fields=len(frames),
                    duration_seconds=float(len(frames)/FIELD_HZ),
                    voices=1, pcm_voices=1, priority='newest note per voice; interrupted notes do not resume',
                    waveform='triangle + independent PCM', percussion=True, loop=False,
                    pcm_source=str(PCM_SOURCE.relative_to(ROOT)),
                    pcm_source_sha256=hashlib.sha256(PCM_SOURCE.read_bytes()).hexdigest(),
                    pcm_sha256=hashlib.sha256(pcm).hexdigest(),pcm_bytes=len(pcm),
                    percussion_attacks=len(percussion), runs=runs)
    args.output.with_suffix('.json').write_text(json.dumps(metadata,indent=2)+'\n')
    print(f'{len(frames)} fields, {metadata["duration_seconds"]:.3f} seconds, {len(data)} score bytes')


if __name__ == '__main__': main()
