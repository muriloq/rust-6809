#!/usr/bin/env python3
"""Check source timing, independent percussion and interruption semantics."""
import unittest
from pathlib import Path
from convert_brickstorm_music import arrange,pack,pcm_samples,FIELD_HZ,PCM_SOURCE


class MusicConversion(unittest.TestCase):
    def test_newest_note_interrupts_without_resuming_older_notes(self):
        frames,hits=arrange(100,200,[(0,0x90,bytes([60,90])),
            (50,0x91,bytes([64,90])),(60,0x80,bytes([60,0])),
            (100,0x81,bytes([64,0]))])
        self.assertEqual(frames,[60]*15+[64]*15+[None]*30)
        self.assertFalse(hits)

    def test_tempo_changes_preserve_total_source_time(self):
        frames,_=arrange(100,200,[(0,0x90,bytes([60,90])),
            (100,0xff,(1_000_000).to_bytes(3,'big'))])
        self.assertEqual(len(frames),round(FIELD_HZ*3/2))
        self.assertEqual(set(frames),{60})

    def test_timpani_program_and_drum_channel_do_not_steal_triangle(self):
        frames,hits=arrange(100,100,[(0,0xc8,bytes([47])),
            (0,0x90,bytes([60,90])),(0,0x98,bytes([48,100])),
            (50,0x99,bytes([49,120]))])
        self.assertEqual(set(frames),{60})
        self.assertEqual(hits,{0:('timpani',48),15:('cymbal',49)})

    def test_sustain_only_releases_the_current_voice(self):
        frames,_=arrange(100,200,[(0,0x90,bytes([60,90])),
            (0,0xb0,bytes([64,127])),(50,0x80,bytes([60,0])),
            (100,0xb0,bytes([64,0]))])
        self.assertEqual(frames,[60]*30+[None]*30)

    def test_pcm_uses_existing_samples_with_safe_mixer_headroom(self):
        hits={0:('timpani',48),1:('timpani',36),2:('cymbal',49)}
        pcm,offsets=pcm_samples(hits,PCM_SOURCE.read_bytes())
        self.assertEqual(set(offsets),set(hits.values()))
        for offset in offsets.values():
            stop=pcm.index(128,offset)
            self.assertGreater(stop-offset,20)
            self.assertTrue(all(-15 <= (v if v<128 else v-256) <= 15 for v in pcm[offset:stop]))

    def test_pcm_attack_splits_a_sustained_note_without_retriggering_it(self):
        frames=[60]*30;hits={5:('timpani',48)}
        data,runs=pack(frames,hits,{('timpani',48):17})
        self.assertEqual([r['fields']for r in runs],[5,25])
        self.assertEqual([r['pcm_offset']for r in runs],[0,17])
        self.assertEqual(runs[0]['phase_step'],runs[1]['phase_step'])
        self.assertEqual(data[-6:],bytes(6))
        self.assertEqual(sum(int.from_bytes(data[i:i+2],'big')for i in range(0,len(data)-6,6)),30)


if __name__=='__main__':unittest.main()
