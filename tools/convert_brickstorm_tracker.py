#!/usr/bin/env python3
"""Render only the user-supplied tracker pattern into CoCo opening assets.

Three AY-style square tone channels use the supplied instrument envelopes.
The explicitly supplied tone/noise percussion definitions are rendered to a
separate PCM lane. No optional ornament, cadence, or additional notes are added.
"""
import argparse
import hashlib
import json
from fractions import Fraction
from itertools import groupby
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'examples/brickstorm/assets/sunrise-pattern.json'
OUTPUT=ROOT/'examples/brickstorm/generated/opening-music.bin'
FIELD_HZ=Fraction(14_318_180,16*14934)
SAMPLES_PER_FIELD=Fraction(99,2)
SAMPLE_HZ=FIELD_HZ*SAMPLES_PER_FIELD


def note_number(name):
    return (int(name[2])+1)*12+{'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}[name[0]]+(name[1]=='#')


def envelope(instrument,age):
    values=instrument['envelope']
    if age<len(values): return values[age]
    if 'loop' in instrument:
        start=instrument['loop'];return values[start+(age-start)%(len(values)-start)]
    return values[-1]


def pcm_sample(instrument,note,tick_hz,clock,*,sample_hz=SAMPLE_HZ):
    """Render the provided percussion definition, including its noise gate."""
    values=instrument['envelope'];length=round(Fraction(len(values),tick_hz)*sample_hz)
    phase=0.;noise_phase=0.;lfsr=1;data=bytearray()
    for sample in range(length):
        age=min(len(values)-1,int(sample*tick_hz/float(sample_hz)))
        pitch=instrument.get('pitch',[0]);semitone=pitch[min(age,len(pitch)-1)]
        phase=(phase+440*2**((note+semitone-69)/12)/float(sample_hz))%1
        tone=1 if phase<.5 else -1
        noise_phase+=clock/(16*instrument['noise_period'])/float(sample_hz)
        while noise_phase>=1:
            lfsr=(lfsr>>1)|(((lfsr^(lfsr>>3))&1)<<16);noise_phase-=1
        noise=1 if lfsr&1 else -1
        noisy=instrument.get('noise',False) or age<instrument.get('noise_ticks',0)
        # AY tone/noise gating; preserve the explicit two-tick timpani noise.
        signal=(1 if tone>0 and noise>0 else -1) if noisy and instrument['tone'] else noise if noisy else tone
        data.append((signal*values[age])&255)
    if 'loop' in instrument:
        loop=round(Fraction(instrument['loop'],tick_hz)*sample_hz)
    else:
        data.append(0);loop=len(data)-1
    return bytes(data),loop


def arrange(pattern):
    events={int(row['row'],16):row for row in pattern['events']}
    states=[dict(note=None,instrument=None,volume=15,age=0) for _ in range(3)]
    frames=[];attacks={};tick_hz=pattern['tick_hz']
    for tick in range(pattern['rows']*pattern['speed']):
        start=round(Fraction(tick,tick_hz)*FIELD_HZ)
        stop=round(Fraction(tick+1,tick_hz)*FIELD_HZ)
        if tick%pattern['speed']==0:
            row=events.get(tick//pattern['speed'],{})
            for channel,state in enumerate(states):
                edit=row.get('ABC'[channel])
                if not edit:continue
                name,number,volume=edit
                if volume is not None:state['volume']=volume
                if name=='R--':state['note']=None;continue
                state.update(note=note_number(name),instrument=number,age=0)
                if number in ('03','04'):
                    attacks[start]=(number,state['note'])
        voices=[]
        for channel,state in enumerate(states):
            instrument=pattern['instruments'].get(state['instrument'])
            if state['note'] is None or state['instrument'] in ('03','04'):
                voices.append((0,0,None))
            else:
                hz=440*2**((state['note']-69)/12)
                detune=instrument.get('channel_c_detune_periods',0) if channel==2 else 0
                if detune:hz=pattern['noise_clock_hz']/(16*(pattern['noise_clock_hz']/(16*hz)+detune))
                step=round(65536*hz/float(SAMPLE_HZ))
                assert 0<step<32768
                volume=round(envelope(instrument,state['age'])*state['volume']/15)
                voices.append((step,volume,state['note']))
            state['age']+=1
        frames.extend([tuple(voices)]*(stop-start))
    return frames,attacks


def convert(pattern):
    frames,attacks=arrange(pattern);pcm=bytearray([0]);offsets={};samples=[]
    for instrument,note in sorted(set(attacks.values())):
        data,loop=pcm_sample(pattern['instruments'][instrument],note,pattern['tick_hz'],pattern['noise_clock_hz'])
        offsets[(instrument,note)]=len(pcm)
        pcm.extend(len(data).to_bytes(2,'big')+loop.to_bytes(2,'big')+data)
        samples.append(dict(instrument=instrument,note=note,offset=offsets[(instrument,note)],length=len(data),loop=loop))
    boundaries={0,len(frames),*attacks}
    boundaries.update(i for i in range(1,len(frames)) if frames[i]!=frames[i-1])
    boundaries=sorted(boundaries);score=bytearray();runs=[]
    for start,stop in zip(boundaries,boundaries[1:]):
        duration=stop-start;hit=attacks.get(start);offset=offsets[hit] if hit else 0
        assert 1<=duration<=255
        channels=[dict(phase_step=step,volume=volume,midi_note=note) for step,volume,note in frames[start]]
        runs.append(dict(start_field=start,fields=duration,channels=channels,pcm_offset=offset,percussion=list(hit) if hit else None))
        score.append(duration)
        for step,volume,_ in frames[start]:score.extend(step.to_bytes(2,'big')+bytes([volume]))
        score.extend(offset.to_bytes(2,'big'))
    score.extend(bytes(12))
    return bytes(score),bytes(pcm),runs,samples,len(frames),len(attacks)


def main():
    parser=argparse.ArgumentParser(__doc__);parser.add_argument('--source',type=Path,default=SOURCE);parser.add_argument('--output',type=Path,default=OUTPUT);args=parser.parse_args()
    pattern=json.loads(args.source.read_text());score,pcm,runs,samples,fields,attacks=convert(pattern)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_bytes(score);args.output.with_name('opening-percussion.bin').write_bytes(pcm)
    digest=hashlib.sha256(args.source.read_bytes()).hexdigest()
    metadata=dict(source=str(args.source.resolve().relative_to(ROOT)),source_type='user-supplied tracker pattern',source_sha256=digest,
        score_sha256=hashlib.sha256(score).hexdigest(),pcm_source=str(args.source.resolve().relative_to(ROOT)),pcm_source_sha256=digest,
        pcm_sha256=hashlib.sha256(pcm).hexdigest(),pcm_bytes=len(pcm),samples=samples,rows=pattern['rows'],speed=pattern['speed'],tick_hz=pattern['tick_hz'],
        field_hz=float(FIELD_HZ),samples_per_field=float(SAMPLES_PER_FIELD),effective_sample_hz=float(SAMPLE_HZ),fields=fields,duration_seconds=float(fields/FIELD_HZ),
        voices=3,pcm_voices=1,waveform='three AY-style square tones + independent PCM',priority='independent tracker channels; newest PCM attack',
        percussion=True,percussion_attacks=attacks,loop=False,runs=runs)
    args.output.with_suffix('.json').write_text(json.dumps(metadata,indent=2)+'\n');print(f'{fields} fields, {metadata["duration_seconds"]:.3f} s, {len(score)} score bytes + {len(pcm)} PCM bytes')


if __name__=='__main__':main()
