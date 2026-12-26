"""Verify the compressed tone tracker and its aligned PCM strike lane."""
from itertools import groupby
from runpy import run_path
import unittest

import convert_orbital_triangles as score


class TimpaniTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        read = run_path(str(score.ROOT.parent/'ebdt/CoCo/port/midi_sg24.py'))['midi_events']
        cls.rows, cls.hits, cls.fields = score.arrange(read)

    def test_compact_tone_score_preserves_pitch_and_field_timing(self):
        data = score.packed(self.rows)
        self.assertEqual(data,score.OUTPUT.read_bytes())
        steps = int.from_bytes(data[8:10],'big')
        for voice,notes in enumerate(zip(*self.rows)):
            cursor = int.from_bytes(data[2*voice:2*voice+2],'big')
            elapsed = 0
            for pitch,group in groupby(notes):
                start = round(elapsed*score.FIELDS_PER_ROW)
                elapsed += sum(1 for _ in group)
                count = round(elapsed*score.FIELDS_PER_ROW)-start
                step = round(65536*440*2**((pitch-69)/12)/score.SAMPLE_HZ) if pitch else 0
                while count:
                    duration,note = data[10+2*data[cursor]:12+2*data[cursor]]
                    self.assertEqual(duration,min(255,count))
                    self.assertEqual(int.from_bytes(data[steps+2*note:steps+2*note+2],'big'),step)
                    cursor += 1
                    count -= duration
            self.assertEqual(data[cursor],0)
            self.assertEqual(round(elapsed*score.FIELDS_PER_ROW),self.fields)

    def test_timpani_stream_replays_its_midi_hits_and_loops_with_tones(self):
        data = score.packed_timpani(self.hits,self.fields)
        self.assertEqual(data,score.TIMPANI_OUTPUT.read_bytes())
        pcm = data[14:14+score.TIMPANI_SAMPLE_SIZE]
        self.assertEqual(pcm[0],0)
        self.assertEqual(pcm[-1],0)
        amplitudes = [int.from_bytes(bytes([sample]),'big',signed=True) for sample in pcm]
        self.assertLessEqual(-score.TIMPANI_AMPLITUDE, min(amplitudes))
        self.assertLess(min(amplitudes), 0)
        self.assertGreater(max(amplitudes), 0)
        self.assertLessEqual(max(amplitudes), score.TIMPANI_AMPLITUDE)
        self.assertEqual(data[-1],0)
        pitches = [None,*sorted(set(self.hits.values()))]
        elapsed = 0
        observed = {}
        for command in data[14+len(pcm):-1]:
            pitch = pitches[command&7]
            if pitch is not None:
                observed[elapsed] = pitch
            duration = command>>3
            self.assertGreater(duration,0)
            elapsed += duration
        self.assertEqual(observed,self.hits)
        self.assertEqual(elapsed,self.fields)


if __name__=='__main__':
    unittest.main()
