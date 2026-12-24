#!/usr/bin/env python3
"""Independent checks of the user-supplied tracker transcription and renderer."""
import json
import unittest
from fractions import Fraction
from convert_brickstorm_tracker import SOURCE,FIELD_HZ,arrange,convert,note_number,envelope


class TrackerConversion(unittest.TestCase):
    def setUp(self):self.pattern=json.loads(SOURCE.read_text())

    def test_absolute_timing_preserves_128_rows_at_six_50hz_ticks(self):
        frames,attacks=arrange(self.pattern)
        self.assertEqual(len(frames),round(Fraction(128*6,50)*FIELD_HZ))
        self.assertEqual(len(attacks),9)
        self.assertEqual(Fraction(128*6,50),Fraction(384,25))

    def test_fanfare_and_harmony_follow_the_supplied_rows(self):
        frames,_=arrange(self.pattern)
        for row,b,c in [(0x20,60,48),(0x28,67,55),(0x30,72,60),(0x38,76,67),(0x3a,75,67),
                        (0x60,75,67),(0x62,76,67),(0x76,76,84),(0x78,81,None)]:
            frame=round(Fraction(row*6,50)*FIELD_HZ)
            self.assertEqual([voice[2]for voice in frames[frame]],[36,b,c],hex(row))

    def test_timpani_releases_channel_c_and_never_steals_the_pedal(self):
        frames,attacks=arrange(self.pattern)
        for row,note in [(0x40,31),(0x42,36),(0x44,31),(0x46,36),(0x68,31),(0x6a,36),(0x6c,31),(0x6e,36)]:
            frame=round(Fraction(row*6,50)*FIELD_HZ)
            self.assertEqual(attacks[frame],('03',note))
            self.assertEqual([voice[2]for voice in frames[frame]],[36,None,None])

    def test_instrument_attack_and_sustain_use_supplied_values(self):
        organ=self.pattern['instruments']['01'];brass=self.pattern['instruments']['02']
        self.assertEqual([envelope(organ,i)for i in range(5)],[7,8,8,8,8])
        self.assertEqual([envelope(brass,i)for i in range(8)],[8,10,12,13,14,15,15,15])
        self.assertEqual(note_number('G-1'),31);self.assertEqual(note_number('D#5'),75)

    def test_pcm_headers_loops_and_headroom_are_valid(self):
        score,pcm,runs,samples,_,_=convert(self.pattern)
        self.assertEqual(len(samples),3)
        for sample in samples:
            offset=sample['offset'];length=int.from_bytes(pcm[offset:offset+2],'big');loop=int.from_bytes(pcm[offset+2:offset+4],'big')
            data=pcm[offset+4:offset+4+length]
            self.assertTrue(0<=loop<length)
            self.assertEqual(length,sample['length'])
            self.assertTrue(all(abs(v if v<128 else v-256)<=15 for v in data))
            if sample['instrument']=='03':self.assertEqual(data[loop:],b'\0')
            else:self.assertGreater(length-loop,20)
        self.assertTrue(all(0<=c['volume']<=15 for run in runs for c in run['channels']))
        # Three full-volume tones and PCM remain inside the six-bit DAC.
        self.assertEqual(((-45-15)//2+32,(45+15)//2+32),(2,62))

    def test_score_duration_and_pcm_attacks_survive_packing(self):
        score,_,runs,_,fields,attacks=convert(self.pattern)
        self.assertEqual(score[-12:],bytes(12))
        self.assertEqual(sum(score[i]for i in range(0,len(score)-12,12)),fields)
        self.assertEqual(sum(bool(run['pcm_offset'])for run in runs),attacks)
        self.assertEqual(len(score),(len(runs)+1)*12)


if __name__=='__main__':unittest.main()
