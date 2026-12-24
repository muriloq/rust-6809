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

    def test_only_channel_b_remains_with_identical_timing_and_percussion(self):
        original,hits,sources=midi_frames(*self.source,self.pattern,tone_channels=(0,1,2))
        self.assertEqual(self.attacks,hits)
        self.assertEqual(len(self.frames),len(original))
        for current,previous,provenance,old_sources in zip(self.frames,original,self.provenance,sources):
            self.assertEqual(current[1],previous[1])
            self.assertEqual(provenance[1],old_sources[1])
            self.assertEqual((current[0],current[2]),((0,0,None),(0,0,None)))
            self.assertEqual([provenance[0],provenance[2]],[None,None])
        _,_,_,_,runs,_,_=self.assets
        self.assertTrue(all(run['mask']&5==0 for run in runs))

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
        self.assertEqual(((-15-15)//2+32,(15+15)//2+32),(17,47))

    def test_source_gaps_remain_silent_and_cymbal_releases_are_not_tones(self):
        frames,hits,_=midi_frames(100,200,[(0,0xc9,bytes([0])),(0,0x99,bytes([49,100])),(100,0x89,bytes([49,0]))],self.pattern)
        self.assertTrue(all(all(step==0 and volume==0 for step,volume,_ in frame)for frame in frames))
        self.assertEqual(hits[0],('04',72))
        self.assertEqual(hits[round(Fraction(1,2)*FIELD_HZ)],('off',0))

if __name__=='__main__':unittest.main()
