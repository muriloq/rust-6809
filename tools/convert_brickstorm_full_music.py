#!/usr/bin/env python3
"""Reduce the complete supplied MIDI using the user's tracker instruments.

All musical events come from the local MIDI; the prompt supplies timbres,
attack/decay envelopes, octave doubling and the bass register. No continuation
is composed beyond the file. Only the first tone part (pedal/organ) is retained, with the existing PCM
percussion lane. The other tone slots remain silent in the playback format.
"""
import argparse
from collections import defaultdict,deque
from fractions import Fraction
from itertools import groupby
import hashlib
import json
from pathlib import Path
from runpy import run_path
from convert_brickstorm_tracker import ROOT,SOURCE,FIELD_HZ,envelope,pcm_sample
MIDI=ROOT/'examples/sprites/Movie_Themes_-_2001_-_Also_Sprach_Zarathustra_Richard_Strauss.mid'
OUTPUT=ROOT/'examples/brickstorm/generated/opening-music.bin'
SAMPLES_PER_FIELD=Fraction(97,2)
SAMPLE_HZ=FIELD_HZ*SAMPLES_PER_FIELD


def midi_frames(division,ending,events,pattern,*,tone_channels=(0,)):
    held=defaultdict(deque);pedal=[False]*16;released=defaultdict(list)
    volume=[127]*16;expression=[127]*16;program=[0]*16
    frames=[];attacks={};provenance=[]
    tempo=500000;previous=elapsed=0;current_pcm=None;serial=0
    def boundary(tick):
        nonlocal elapsed,previous
        elapsed+=(tick-previous)*tempo;previous=tick
        return round(Fraction(elapsed,division*1000000)*FIELD_HZ)
    def choose(channels,highest=True,exclude=None):
        for channel in channels:
            options=[(note,queue[-1])for (ch,note),queue in held.items()if ch==channel and queue and note!=exclude]
            if options:
                note,event=(max if highest else min)(options,key=lambda item:item[0])
                return channel,note,event
        return None
    def tones(frame):
        bass=choose((2,7),False)
        lead=choose((4,0,3,5,6))
        harmony=choose((3,5,6),exclude=lead[1] if lead else None)
        if harmony is None:harmony=choose((3,5,6))
        selected=(bass,lead,harmony);voices=[];sources=[]
        for part,chosen in enumerate(selected):
            if part not in tone_channels or chosen is None:voices.append((0,0,None));sources.append(None);continue
            channel,raw,event=chosen;note=raw
            if part==0 and note<36:note+=12
            if part==2 and lead and note==lead[1]:note-=12
            while note>84:note-=12
            instrument=pattern['instruments']['01' if part==0 else '02']
            age=int(Fraction(max(0,frame-event['frame'])*pattern['tick_hz'],1)/FIELD_HZ)
            gain=envelope(instrument,age)*volume[channel]*expression[channel]*event['velocity']
            amplitude=round(Fraction(gain,127**3))
            hz=440*2**((note-69)/12)
            if part==2:
                fine=instrument.get('channel_c_detune_periods',0)
                hz=pattern['noise_clock_hz']/(16*(pattern['noise_clock_hz']/(16*hz)+fine))
            step=round(65536*hz/float(SAMPLE_HZ));assert 0<step<32768
            voices.append((step if amplitude else 0,amplitude,note if amplitude else None))
            sources.append(dict(channel=channel,midi_note=raw,rendered_note=note,on_field=event['frame']))
        return tuple(voices),sources
    def advance(stop):
        for frame in range(len(frames),stop):
            voices,sources=tones(frame);frames.append(voices);provenance.append(sources)
    for tick,group in groupby(events,key=lambda event:event[0]):
        field=boundary(tick);advance(field)
        for _,status,data in group:
            if status==255:tempo=int.from_bytes(data,'big');continue
            channel=status&15;operation=status>>4
            if operation==12:program[channel]=data[0];continue
            if operation==11:
                control,value=data
                if control==7:volume[channel]=value
                elif control==11:expression[channel]=value
                elif control==64:
                    pedal[channel]=value>=64
                    if not pedal[channel]:
                        for key in released[channel]:
                            if held[key]:held[key].popleft()
                        released[channel].clear()
                elif control in (120,123):
                    for key in list(held):
                        if key[0]==channel:held[key].clear()
                continue
            if operation==14:
                if data!=bytes([0,64]):raise ValueError('Noncentral MIDI pitch bend needs explicit support')
                continue
            if operation not in (8,9):continue
            note,velocity=data;key=(channel,note)
            on=operation==9 and velocity>0
            if channel==9 or program[channel]==47:
                if on:
                    instrument='04' if channel==9 else '03'
                    # Noise-only cymbal pitch does not require duplicate PCM.
                    attacks[field]=(instrument,72 if instrument=='04' else note)
                    current_pcm=key
                elif channel==9 and current_pcm==key:
                    attacks[field]=('off',0);current_pcm=None
                continue
            if on:
                serial+=1;held[key].append(dict(frame=field,velocity=velocity,serial=serial))
            elif held[key]:
                if pedal[channel]:released[channel].append(key)
                else:held[key].popleft()
    advance(boundary(ending))
    return frames,attacks,provenance


def inspect(frames,attacks,pattern):
    tones={tone for frame in frames for tone in frame};changed=[];fixed=[]
    last=None
    for i,frame in enumerate(frames):
        if frame!=last or i in attacks:
            mask=sum(1<<j for j,tone in enumerate(frame)if last is None or tone!=last[j])
            changed.append(2+mask.bit_count()+int(i in attacks));fixed.append(5);last=frame
    pcm=1;unique=set(attacks.values())-{('off',0)}
    for inst,note in sorted(unique):pcm+=4+len(pcm_sample(pattern['instruments'][inst],note,pattern['tick_hz'],pattern['noise_clock_hz'])[0])
    return dict(fields=len(frames),seconds=float(len(frames)/FIELD_HZ),tone_entries=len(tones),commands=len(changed),sparse_score_bytes=sum(changed)+3,fixed_score_bytes=sum(fixed)+5,pcm_bytes=pcm,attacks=len(attacks),samples=sorted(unique))


def pack(frames,attacks,provenance,pattern):
    # ID 0 continues playback; ID 1 explicitly releases the cymbal tail.
    pcm=bytearray([0])+bytes([0,1,0,0,0]);pcm_offsets=[0,1]
    sample_ids={('off',0):1};samples=[dict(instrument='off',note=0,offset=1,length=1,loop=0)]
    for inst,note in sorted(set(attacks.values())-{('off',0)}):
        data,loop=pcm_sample(pattern['instruments'][inst],note,pattern['tick_hz'],pattern['noise_clock_hz'],sample_hz=SAMPLE_HZ)
        sample_ids[(inst,note)]=len(pcm_offsets);pcm_offsets.append(len(pcm))
        samples.append(dict(instrument=inst,note=note,offset=len(pcm),length=len(data),loop=loop))
        pcm.extend(len(data).to_bytes(2,'big')+loop.to_bytes(2,'big')+data)
    # A code selects high step, low step and amplitude from parallel columns.
    pool={(0,0):0}
    for frame in frames:
        for step,volume,_ in frame:pool.setdefault((step,volume),len(pool))
    if len(pool)>256:raise ValueError('The tone dictionary exceeds 256 entries')
    dictionary=bytes(step>>8 for step,_ in pool)+bytes(step&255 for step,_ in pool)+bytes(volume for _,volume in pool)
    canonical=[tuple((step,volume)for step,volume,_ in frame)for frame in frames]
    boundaries={0,len(frames),*(i for i in attacks if i<len(frames))}
    boundaries.update(i for i in range(1,len(frames))if canonical[i]!=canonical[i-1])
    boundaries=sorted(boundaries);score=bytearray();runs=[];last=((0,0),)*3
    for start,stop in zip(boundaries,boundaries[1:]):
        state=canonical[start];hit=attacks.get(start);mask=sum(1<<i for i,value in enumerate(state)if value!=last[i])
        if hit:mask|=8
        remaining=stop-start
        while remaining:
            duration=min(255,remaining);command=len(score)
            score.append((min(duration,15)<<4)|mask)
            if duration>=15:score.append(duration)
            for part in range(3):
                if mask&(1<<part):score.append(pool[state[part]]^128)
            attack_id=sample_ids[hit] if hit else 0
            if mask&8:score.append(attack_id)
            channels=[dict(phase_step=step,volume=volume,midi_note=note)for step,volume,note in frames[start]]
            runs.append(dict(start_field=start+(stop-start-remaining),fields=duration,score_offset=command,
                next_offset=len(score),mask=mask,channels=channels,pcm_offset=pcm_offsets[attack_id] if attack_id else 0,
                percussion=list(hit)if hit else None,midi_sources=provenance[start]))
            remaining-=duration;mask=0;hit=None
        last=state
    score.append(0)
    table=b''.join(offset.to_bytes(2,'big')for offset in pcm_offsets)
    if len(score)>1536:raise ValueError(f'Packed score needs {len(score)} bytes; opening cache has 1536')
    return bytes(score),dictionary,table,bytes(pcm),runs,samples,len(pool)


def main():
    parser=argparse.ArgumentParser(__doc__);parser.add_argument('--midi',type=Path,default=MIDI);parser.add_argument('--pattern',type=Path,default=SOURCE);parser.add_argument('--output',type=Path,default=OUTPUT);args=parser.parse_args()
    pattern=json.loads(args.pattern.read_text());read=run_path(str(ROOT.parent/'ebdt/CoCo/port/midi_sg24.py'))['midi_events']
    source=read(args.midi.read_bytes());frames,attacks,provenance=midi_frames(*source,pattern)
    score,dictionary,table,pcm,runs,samples,count=pack(frames,attacks,provenance,pattern)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    for name,data in [(args.output.name,score),('opening-voices.bin',dictionary),('opening-percussion-table.bin',table),('opening-percussion.bin',pcm)]:
        args.output.with_name(name).write_bytes(data)
    digest=hashlib.sha256(args.pattern.read_bytes()).hexdigest()
    metadata=dict(source=str(args.pattern.resolve().relative_to(ROOT)),source_type='complete local MIDI with user tracker instruments',source_sha256=digest,
        midi_source=str(args.midi.resolve().relative_to(ROOT)),midi_sha256=hashlib.sha256(args.midi.read_bytes()).hexdigest(),midi_division=source[0],midi_end_tick=source[1],
        score_sha256=hashlib.sha256(score).hexdigest(),voice_table_sha256=hashlib.sha256(dictionary).hexdigest(),voice_entries=count,
        percussion_table_sha256=hashlib.sha256(table).hexdigest(),pcm_source=str(args.pattern.resolve().relative_to(ROOT)),pcm_source_sha256=digest,
        pcm_sha256=hashlib.sha256(pcm).hexdigest(),pcm_bytes=len(pcm),samples=samples,
        score_format='packed duration/mask + changed voice IDs + optional PCM ID',score_address=0x4400,score_bytes=len(score),
        field_hz=float(FIELD_HZ),samples_per_field=float(SAMPLES_PER_FIELD),effective_sample_hz=float(SAMPLE_HZ),fields=len(frames),duration_seconds=float(len(frames)/FIELD_HZ),
        voices=1,voice_slots=3,active_tone_channels=[0],pcm_voices=1,waveform='first AY-style tone channel + independent PCM',priority='first tone channel (pedal/organ); newest PCM attack',
        percussion=True,percussion_attacks=sum(hit[0]!='off'for field,hit in attacks.items()if field<len(frames)),
        percussion_releases=sum(hit[0]=='off'for field,hit in attacks.items()if field<len(frames)),
        octave_mapping='bass below C2 raised one octave; unison horn harmony lowered one octave; upper strings folded below C7',
        loop=False,runs=runs)
    args.output.with_suffix('.json').write_text(json.dumps(metadata,indent=2)+'\n')
    print(f'{len(frames)} fields, {metadata["duration_seconds"]:.3f} s; score {len(score)}, voice dictionary {len(dictionary)}, PCM {len(pcm)} bytes')


if __name__=='__main__':main()
