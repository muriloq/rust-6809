#!/usr/bin/env python3
"""Audit the entire supplied MIDI reduction against the native opening sequencer.

Checks every source-derived RLE boundary and field interval, including PCM
attacks, note rests and a complete repeat; samples the real DAC routine for pitch.
"""
import argparse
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
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'build/brickstorm')
    parser.add_argument('--music-assets',type=Path,default=ROOT/'examples/brickstorm/generated')
    args=parser.parse_args();out=args.output.resolve()
    os.environ.setdefault('XROAR',str(ROOT/'.tools/xroar-input/bin/xroar'))
    # Raster alignment is separately audited by test_brickstorm.py. Avoid a
    # whole-pattern raw raster capture when this test only needs cycle counters.
    os.environ.pop('TINY_RASTER_TRACE',None)
    files=read_files(prepare((out/'brstorm.dsk').read_bytes(),entry='BRSTORM.BAS'))
    disk=out/'music-probe.dsk'
    disk.write_bytes(disk_image([(n,f['type'],f['ascii'],f['data'])for n,f in files.items()]+
                               [('TEST.BAS',0,255,b'10 RUN "BRSTORM"\r')]))
    labels=symbols(out/'intro.map');game=symbols(out/'target/program.map')
    music=json.loads((args.music_assets/'opening-music.json').read_text())
    active=music['active_tone_channels']
    report={'disk_sha256':hashlib.sha256((out/'brstorm.dsk').read_bytes()).hexdigest()}
    assert all(row['channels'][part]['phase_step']==0 and row['channels'][part]['volume']==0
               for row in music['runs'] for part in range(3) if part not in active), 'inactive channels must stay silent'
    with CoCo(disk,out/'music-xroar.log',pseudo_regs=True) as machine:
        r=machine.remote;r.sock.settimeout(30);release(r)
        r.until(labels['brickstorm_opening'])
        opening_return=int.from_bytes(r.read(r.registers()['s'],2),'big')
        pcm=(args.music_assets/'opening-percussion.bin').read_bytes()
        controls=[r.read(address,1)[0]&63 for address in (0xff01,0xff03,0xff21,0xff23)]
        dac=r.read(0xff20,1);video=r.read(0xff22,1)
        r.until(labels['brickstorm_opening_field'])
        cursor=int.from_bytes(r.read(labels['brickstorm_opening_cursor'],2),'big')
        run=next(i for i,row in enumerate(music['runs']) if row['next_offset']==cursor-labels['brickstorm_opening_score'])
        remaining=int.from_bytes(r.read(labels['brickstorm_opening_remaining'],1),'big')
        field=music['runs'][run]['start_field']+music['runs'][run]['fields']-remaining
        previous=ticks(r);periods=[];attacks=0;pcm_fields=0
        assert field==0,('unexpected first audited field',field)
        position=labels['pcm_silence'];pcm_limit=position+1;pcm_repeat=pcm_cutoff=position
        def advance_pcm(samples):
            nonlocal position
            for _ in range(samples):
                if position>=pcm_limit:position=pcm_repeat
                if position<pcm_cutoff:position+=1
        assert music['loop']
        score_fields=music['fields']
        first_voices=r.read(labels['brickstorm_opening_voices'],15)
        for absolute_field in range(score_fields*2):
            field=absolute_field%score_fields
            if field==0:
                run=0
                position=labels['pcm_silence'];pcm_limit=position+1;pcm_repeat=pcm_cutoff=position
            current=music['runs'][run]
            data=r.read(labels['brickstorm_opening_voices'],15)
            if field==0:
                assert data==first_voices,('loop oscillator reset',absolute_field)
            expected_channels=current['channels']
            for channel,expected_channel in enumerate(expected_channels):
                base=channel*5;step=int.from_bytes(data[base+2:base+4],'big');volume=data[base+4]
                assert (step,volume)==(expected_channel['phase_step'],expected_channel['volume']),('channel',field,channel,step,volume,expected_channel)
            if field==current['start_field'] and current['pcm_offset']:
                offset=current['pcm_offset'];position=labels['pcm_data']+offset+4
                length=int.from_bytes(pcm[offset:offset+2],'big');loop=int.from_bytes(pcm[offset+2:offset+4],'big')
                pcm_limit=position+length;pcm_repeat=position+loop;attacks+=1
                pcm_cutoff=pcm_repeat if loop==length-1 else pcm_limit
            assert int.from_bytes(r.read(labels['pcm_cutoff'],2),'big')==pcm_cutoff,('PCM priority boundary',field)
            pcm_fields+=int(position<pcm_cutoff or pcm_repeat<pcm_cutoff)
            count=11 if r.read(labels['brickstorm_opening_delay'],1)==bytes([68]) else 12
            advance_pcm(count)
            assert r.registers()['y']==position,('PCM playback cursor',field,r.registers()['y'],position)
            advance_pcm(37)
            r.until(labels['brickstorm_opening_field'])
            now=ticks(r);period=delta_cycles(previous,now);periods.append(period)
            if len(periods)>1:
                assert abs(periods[-1]+periods[-2]-29868)<=2,('field drift',field,periods[-4:])
            previous=now
            if run+1<len(music['runs']) and field+1>=music['runs'][run+1]['start_field']:run+=1
        assert attacks==2*(music['percussion_attacks']+music['percussion_releases']),attacks
        cursor=int.from_bytes(r.read(labels['brickstorm_opening_cursor'],2),'big')
        assert cursor==labels['brickstorm_opening_score']+music['runs'][0]['next_offset']
        assert r.read(labels['brickstorm_opening_voices'],15)==first_voices
        report.update(score_fields=music['fields'],percussion_triggers=attacks,
                      percussion_attacks=music['percussion_attacks'],percussion_releases=music['percussion_releases'],
                      field_cycle_values=sorted(set(periods)),score_loop='PASS',complete_passes=2,
                      pcm_priority_fields=pcm_fields,pcm_playback_cursor='PASS')
        monitor(r,'input key 32 1');r.until(opening_return);monitor(r,'input reset')
        assert [r.read(address,1)[0]&63 for address in (0xff01,0xff03,0xff21,0xff23)]==controls
        assert r.read(0xff20,1)[0]&252==dac[0]&252
        assert r.read(0xff22,1)[0]&248==8
        assert ((r.registers()['sam']>>3)&127)*512==0x4a00
        assert r.read(0x4a00,512)==bytes([128])*512
        r.until(game['std_banked_start'])
        report['pia_dac_restored_and_black_handoff']='PASS'
    # Probe a stable audible part separately so the main audit covers every
    # field, including rests before the first active tone enters.
    assert active and music['tone_mix_lanes']==music['pcm_voices']==1
    last_percussion=None
    for probe in music['runs']:
        if probe['percussion']:
            last_percussion=probe['percussion'][0]
        if (last_percussion in (None,'off') and probe['fields']>=26
                and all(probe['channels'][part]['volume'] for part in active)):
            break
    else:
        raise AssertionError('No stable passage with every active tone and silent PCM')
    with CoCo(disk,out/'music-pitch-xroar.log',pseudo_regs=True) as machine:
        r=machine.remote;r.sock.settimeout(30);release(r)
        r.until(labels['brickstorm_opening'])
        for _ in range(probe['start_field']+1):r.until(labels['brickstorm_opening_field'])
        samples=[];stamps=[];previous_phases=None
        for _ in range(1100):
            r.until(labels['brickstorm_opening_audio'])
            registers=r.registers();value=registers['a']>>2
            state=r.read(labels['brickstorm_opening_voices'],15)
            phases=[int.from_bytes(state[i:i+2],'big')for i in (0,5,10)]
            mix=sum((1 if phase<32768 else -1)*state[5*channel+4]
                    for channel,phase in enumerate(phases))
            assert value==mix//2+32,('tone DAC mix without percussion',value,mix)
            if previous_phases is not None:
                for channel,phase in enumerate(phases):
                    step=int.from_bytes(state[5*channel+2:5*channel+4],'big')
                    assert (phase-previous_phases[channel])&65535==step
            previous_phases=phases
            samples.append(value);stamps.append(ticks(r))
        cadence=[delta_cycles(a,b)for a,b in zip(stamps,stamps[1:])]
        assert statistics.median(cadence)==285,cadence[:25]
        amplitude=sum(tone['volume']for tone in probe['channels'])
        assert min(samples)>=32-(amplitude+1)//2 and max(samples)<=32+amplitude//2
        # A volume of one becomes DAC codes 31 and 32 after the signed shift.
        assert (min(samples),max(samples))==(32-(amplitude+1)//2,32+amplitude//2)
        # Inject a real one-shot while the active tones are audible.
        # Its samples win until the tail, when tones resume immediately.
        percussion=next(sample for sample in music['samples'] if sample['instrument']=='03')
        base=labels['pcm_data']+percussion['offset']+4
        cutoff=base+percussion['loop']
        r.set_register('y',cutoff-8)
        for name,value in [('pcm_end',cutoff+1),('pcm_loop',cutoff),('pcm_cutoff',cutoff)]:
            r.write(labels[name],value.to_bytes(2,'big'))
        for index in range(8):
            r.until(labels['brickstorm_opening_audio']);regs=r.registers()
            value=r.read(cutoff-8+index,1)[0];value=value if value<128 else value-256
            assert regs['y']==cutoff-7+index
            assert regs['a']>>2==value//2+32,('tones leaked into PCM',index,value)
        for _ in range(8):
            r.until(labels['brickstorm_opening_audio']);regs=r.registers()
            assert regs['y']==cutoff
            state=r.read(labels['brickstorm_opening_voices'],15)
            tone=sum((1 if int.from_bytes(state[i:i+2],'big')<32768 else -1)*state[i+4]for i in (0,5,10))
            assert regs['a']>>2==tone//2+32,'tones did not resume after PCM'
        report['pcm_priority_and_tone_resume']='PASS'
        report.update(sample_cycles_median=statistics.median(cadence),
                      tone_channels=active,tone_mix_lanes=1,priority_pcm_lanes=1,mixed_dac_samples=len(samples),
                      tone_dac_range=[min(samples),max(samples)],probe_start_field=probe['start_field'],
                      phase_steps_and_dac_mix='PASS')
    report['integration']='PASS'
    (out/'opening-music-verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
