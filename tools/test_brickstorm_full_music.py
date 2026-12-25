#!/usr/bin/env python3
"""Validate full-source coverage, source-derived notes and sparse playback."""
import json
import unittest
from fractions import Fraction
from pathlib import Path
from runpy import run_path
from convert_brickstorm_tracker import ROOT,SOURCE
from convert_brickstorm_full_music import MIDI,FIELD_HZ,midi_frames,pack

class CompleteMusic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pattern=json.loads(SOURCE.read_text())
        cls.read=staticmethod(run_path(str(ROOT.parent/'ebdt/CoCo/port/midi_sg24.py'))['midi_events'])
        cls.source=cls.read(MIDI.read_bytes())
        cls.frames,cls.attacks,cls.provenance=midi_frames(*cls.source,cls.pattern)
        cls.assets=pack(cls.frames,cls.attacks,cls.provenance,cls.pattern)

    def test_complete_original_midi_tempo_map_and_end(self):
        division,ending,events=self.source;elapsed=previous=0;tempo=500000
        for tick,status,data in events:
            elapsed+=(tick-previous)*tempo;previous=tick
            if status==255:tempo=int.from_bytes(data,'big')
        elapsed+=(ending-previous)*tempo
        self.assertEqual(len(self.frames),round(Fraction(elapsed,division*1000000)*FIELD_HZ))
        self.assertEqual(ending,26940)
        self.assertGreater(len(self.frames)/float(FIELD_HZ),74)
        self.assertLess(len(self.frames)/float(FIELD_HZ),76)

    def test_every_selected_tone_comes_from_a_midi_note(self):
        notes={(status&15,data[0])for _,status,data in self.source[2]if status>>4==9 and data[1]}
        for frame,sources in zip(self.frames,self.provenance):
            for tone,source in zip(frame,sources):
                if source:
                    self.assertIn((source['channel'],source['midi_note']),notes)
                    self.assertIn(source['rendered_note']-source['midi_note'],(-12,0,12))
                self.assertTrue(0<=tone[1]<=15)
                self.assertTrue(0<=tone[0]<32768)

    def test_ab_without_c_preserves_percussion_and_duration(self):
        muted,hits,sources=midi_frames(*self.source,self.pattern,tone_channels=(0,1))
        self.assertEqual(self.attacks,hits)
        self.assertEqual(len(self.frames),len(muted))
        for current,previous,provenance,old_sources in zip(self.frames,muted,self.provenance,sources):
            self.assertEqual(current[:2],previous[:2])
            self.assertEqual(provenance[:2],old_sources[:2])
            self.assertEqual(previous[2],(0,0,None))
            self.assertIsNone(old_sources[2])
        self.assertTrue(all(any(frame[part][1]>0 for frame in self.frames)for part in range(3)))
        _,_,_,_,runs,_,_=self.assets
        self.assertTrue(any(run['mask']&1 for run in runs))

    def test_each_part_keeps_highest_note_and_retains_unisons(self):
        events=[(0,0x92,bytes([36,127])),(0,0x92,bytes([48,127])),
                (0,0x94,bytes([60,127])),(0,0x94,bytes([72,127])),
                (0,0x93,bytes([67,127])),(0,0x93,bytes([72,127])),
                (100,0x82,bytes([48,0])),(200,0x84,bytes([72,0])),
                (300,0x83,bytes([72,0]))]
        frames,_,sources=midi_frames(100,400,events,self.pattern)
        def at(tick):return round(Fraction(tick,200)*FIELD_HZ)
        for tick,expected in [(0,[48,72,72]),(100,[36,72,72]),(200,[36,60,72]),(300,[36,60,67])]:
            self.assertEqual([s['midi_note']for s in sources[at(tick)]],expected)
            self.assertEqual([tone[2]for tone in frames[at(tick)]],expected)

    def test_highest_sustained_note_releases_to_the_lower_held_note(self):
        events=[(0,0x92,bytes([36,127])),(0,0x92,bytes([48,127])),
                (50,0xb2,bytes([64,127])),(100,0x82,bytes([48,0])),
                (200,0xb2,bytes([64,0]))]
        _,_,sources=midi_frames(100,300,events,self.pattern)
        self.assertEqual(sources[round(Fraction(1,2)*FIELD_HZ)][0]['midi_note'],48)
        self.assertEqual(sources[round(FIELD_HZ)][0]['midi_note'],36)

    def test_percussion_has_full_midi_timpani_and_cymbal_material(self):
        played={hit for hit in self.attacks.values()if hit[0]!='off'}
        self.assertEqual({note for inst,note in played if inst=='03'},{36,43,48,50,52})
        self.assertIn(('04',72),played)
        self.assertIn(('off',0),set(self.attacks.values()))
        self.assertGreater(sum(hit[0]!='off' for hit in self.attacks.values()),200)

    def test_sparse_stream_exactly_decodes_active_and_silent_channels(self):
        score,dictionary,table,pcm,runs,samples,count=self.assets
        self.assertLessEqual(len(score),1536)
        self.assertLessEqual(count,256)
        cursor=0;decoded=[];state=[(0,0)]*3;triggers={}
        while score[cursor]:
            header=score[cursor];cursor+=1;duration=header>>4;mask=header&15
            if duration==15:duration=score[cursor];cursor+=1
            for voice in range(3):
                if mask&(1<<voice):
                    code=score[cursor]^128;cursor+=1
                    state[voice]=(dictionary[code]*256+dictionary[count+code],dictionary[2*count+code])
            if mask&8:
                code=score[cursor];cursor+=1
                triggers[len(decoded)]=int.from_bytes(table[2*code:2*code+2],'big')
            decoded.extend([tuple(state)]*duration)
        self.assertEqual(cursor,len(score)-1)
        self.assertEqual(decoded,[tuple((step,volume)for step,volume,_ in frame)for frame in self.frames])
        self.assertEqual(triggers,{run['start_field']:run['pcm_offset']for run in runs if run['mask']&8})

    def test_pcm_headers_end_loops_and_mix_headroom(self):
        _,_,_,pcm,_,samples,_=self.assets
        self.assertEqual(len(samples),7)
        for sample in samples:
            offset=sample['offset'];length=int.from_bytes(pcm[offset:offset+2],'big');loop=int.from_bytes(pcm[offset+2:offset+4],'big')
            self.assertTrue(0<=loop<length)
            data=pcm[offset+4:offset+4+length]
            self.assertTrue(all(abs(value if value<128 else value-256)<=15 for value in data))
            if sample['instrument']!='04':self.assertEqual(data[loop:],b'\0')
        self.assertEqual(((-45)//2+32,(45)//2+32),(9,54))

    def test_source_gaps_remain_silent_and_cymbal_releases_are_not_tones(self):
        frames,hits,_=midi_frames(100,200,[(0,0xc9,bytes([0])),(0,0x99,bytes([49,100])),(100,0x89,bytes([49,0]))],self.pattern)
        self.assertTrue(all(all(step==0 and volume==0 for step,volume,_ in frame)for frame in frames))
        self.assertEqual(hits[0],('04',72))
        self.assertEqual(hits[round(Fraction(1,2)*FIELD_HZ)],('off',0))

if __name__=='__main__':unittest.main()
