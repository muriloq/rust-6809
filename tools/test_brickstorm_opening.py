#!/usr/bin/env python3
"""Audit the entire supplied MIDI reduction against the native opening sequencer.

Checks every source-derived RLE boundary and field interval, including PCM
attacks, note rests and completion; samples the real DAC routine for pitch.
"""
import hashlib
import json
import os
import statistics
from pathlib import Path
from bench_measure import delta_cycles, monitor, ticks, MASTER_HZ
from coco import CoCo
from ebdt_disk import disk_image,read_files
from smoke import symbols
from std_disk_gate import prepare,release
ROOT=Path(__file__).resolve().parents[1]


def main():
    out=ROOT/'build/brickstorm'
    os.environ.setdefault('XROAR',str(ROOT/'.tools/xroar-input/bin/xroar'))
    # Raster alignment is separately audited by test_brickstorm.py. Avoid a
    # whole-pattern raw raster capture when this test only needs cycle counters.
    os.environ.pop('TINY_RASTER_TRACE',None)
    files=read_files(prepare((out/'brstorm.dsk').read_bytes(),entry='BRSTORM.BAS'))
    disk=out/'music-probe.dsk'
    disk.write_bytes(disk_image([(n,f['type'],f['ascii'],f['data'])for n,f in files.items()]+
                               [('TEST.BAS',0,255,b'10 RUN "BRSTORM"\r')]))
    labels=symbols(out/'intro.map');game=symbols(out/'target/program.map')
    music=json.loads((ROOT/'examples/brickstorm/generated/opening-music.json').read_text())
    report={'disk_sha256':hashlib.sha256((out/'brstorm.dsk').read_bytes()).hexdigest()}
    with CoCo(disk,out/'music-xroar.log',pseudo_regs=True) as machine:
        r=machine.remote;r.sock.settimeout(30);release(r)
        r.until(labels['brickstorm_opening'])
        opening_return=int.from_bytes(r.read(r.registers()['s'],2),'big')
        pcm=(ROOT/'examples/brickstorm/generated/opening-percussion.bin').read_bytes()
        controls=[r.read(address,1)[0]&63 for address in (0xff01,0xff03,0xff21,0xff23)]
        dac=r.read(0xff20,1);video=r.read(0xff22,1)
        r.until(labels['brickstorm_opening_field'])
        cursor=int.from_bytes(r.read(labels['brickstorm_opening_cursor'],2),'big')
        run=next(i for i,row in enumerate(music['runs']) if row['next_offset']==cursor-labels['brickstorm_opening_score'])
        remaining=int.from_bytes(r.read(labels['brickstorm_opening_remaining'],1),'big')
        field=music['runs'][run]['start_field']+music['runs'][run]['fields']-remaining
        previous=ticks(r);periods=[];attacks=0
        while field < music['fields']+3:
            current=music['runs'][run]
            data=r.read(labels['brickstorm_opening_voices'],15)
            expected_channels=current['channels'] if field<music['fields'] else [dict(phase_step=0,volume=0)]*3
            for channel,expected_channel in enumerate(expected_channels):
                base=channel*5;step=int.from_bytes(data[base+2:base+4],'big');volume=data[base+4]
                assert (step,volume)==(expected_channel['phase_step'],expected_channel['volume']),('channel',field,channel,step,volume,expected_channel)
            if field==current['start_field'] and current['pcm_offset']:
                count=11 if r.read(labels['brickstorm_opening_delay'],1)==bytes([68]) else 12
                base=labels['pcm_data']+current['pcm_offset']+4
                offset=current['pcm_offset'];length=int.from_bytes(pcm[offset:offset+2],'big');loop=int.from_bytes(pcm[offset+2:offset+4],'big')
                position=0
                for _ in range(count):
                    if position==length:position=loop
                    position+=1
                assert r.registers()['y']==base+position,('PCM attack',field,r.registers()['y'],base,position)
                attacks+=1
            r.until(labels['brickstorm_opening_field'])
            now=ticks(r);period=delta_cycles(previous,now);periods.append(period)
            if len(periods)>1:
                assert abs(periods[-1]+periods[-2]-29868)<=2,('field drift',field,periods[-4:])
            previous=now;field+=1
            if run+1<len(music['runs']) and field>=music['runs'][run+1]['start_field']:run+=1
        assert attacks==music['percussion_attacks']+music['percussion_releases'],(attacks,music['percussion_attacks'])
        assert int.from_bytes(r.read(labels['brickstorm_opening_step'],2),'big')==0
        assert r.read(r.registers()['y']-1,1)==b'\0'
        report.update(score_fields=music['fields'],percussion_triggers=attacks,
                      percussion_attacks=music['percussion_attacks'],percussion_releases=music['percussion_releases'],
                      field_cycle_values=sorted(set(periods)),score_and_silent_end='PASS')
        monitor(r,'input key 32 1');r.until(opening_return);monitor(r,'input reset')
        assert [r.read(address,1)[0]&63 for address in (0xff01,0xff03,0xff21,0xff23)]==controls
        assert r.read(0xff20,1)[0]&252==dac[0]&252
        assert r.read(0xff22,1)[0]&248==8
        assert ((r.registers()['sam']>>3)&127)*512==0x4a00
        assert r.read(0x4a00,512)==bytes([128])*512
        r.until(game['std_banked_start'])
        report['pia_dac_restored_and_black_handoff']='PASS'
    # Probe a stable audible part separately so the main audit covers every
    # field, including the initial rest when channel B has not entered yet.
    active=music['active_tone_channels'][0]
    first_pcm=next(row['start_field']for row in music['runs']if row['pcm_offset'])
    probe=next(row for row in music['runs']if row['channels'][active]['volume']
               and row['fields']>=26 and row['start_field']+26<first_pcm)
    with CoCo(disk,out/'music-pitch-xroar.log',pseudo_regs=True) as machine:
        r=machine.remote;r.sock.settimeout(30);release(r)
        r.until(labels['brickstorm_opening'])
        for _ in range(probe['start_field']+1):r.until(labels['brickstorm_opening_field'])
        samples=[];stamps=[]
        for _ in range(1100):
            r.until(labels['brickstorm_opening_audio'])
            samples.append(r.registers()['a']>>2);stamps.append(ticks(r))
        cadence=[delta_cycles(a,b)for a,b in zip(stamps,stamps[1:])]
        assert statistics.median(cadence)==285,cadence[:25]
        tone=probe['channels'][active];amplitude=tone['volume']
        assert [min(samples),max(samples)]==[32-(amplitude+1)//2,32+amplitude//2]
        rising=[stamp for index,stamp in enumerate(stamps)if index and samples[index-1]<32<=samples[index]]
        hz=(len(rising)-1)*(MASTER_HZ/16)/delta_cycles(rising[0],rising[-1])
        expected=440*2**((tone['midi_note']-69)/12)
        assert abs(hz/expected-1)<.015,(hz,expected)
        report.update(sample_cycles_median=statistics.median(cadence),
                      tone_channel=active,tone_dac_range=[min(samples),max(samples)],
                      measured_note_hz=hz,probe_start_field=probe['start_field'])
    report['integration']='PASS'
    (out/'opening-music-verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
