#!/usr/bin/env python3
"""Verify exact silhouettes and native single-ink output for every sprite pose."""
from collections import Counter
import json
import unittest
from pack_orbital_art import ACTORS, MODES, PMODE3_ENEMIES, PMODE3_INK, frames, monochrome_bytes, pack
from pack_orbital_hud import earth, shield

def pixels(data,sg):
    return [bool(byte&mask)for byte in data for mask in (10,5)]if sg else [(byte>>shift)&3!=0 for byte in data for shift in (6,4,2,0)]

class MonochromeTests(unittest.TestCase):
    def test_other_modes_preserve_the_original_silhouettes(self):
        self.assertEqual(len(ACTORS),8);self.assertEqual(len(list(frames())),29)
        for mode in MODES:
            original=pack(mode,original_colors=True);converted=pack(mode);sg=mode.startswith('sg24')
            self.assertEqual(len(original),len(converted))
            if sg:
                self.assertEqual(pixels(original,sg),pixels(converted,sg))
            if sg:self.assertTrue(all(b==0x80 or b&0xf0==0xc0 for b in converted))
            else:self.assertEqual({(b>>shift)&3 for b in converted for shift in (6,4,2,0)},
                                  {0,1,2,3})

    def test_pmode3_pose_palettes_and_planet_rim(self):
        art = pack('pmode3')
        source = json.loads(PMODE3_ENEMIES.read_text())
        colors = ('gry', 'bgry', 'gry', 'gry', 'gry', 'gry', 'gry')
        offset = 0
        for actor, pose, size in frames():
            length = size * size // 4
            if actor in source:
                drawing = ''.join(source[actor][pose-1])
                actual = [(byte >> shift) & 3 for byte in art[offset:offset+length]
                          for shift in (6, 4, 2, 0)]
                self.assertEqual(actual, [PMODE3_INK[cell] for cell in drawing])
                counts = Counter(drawing)
                del counts['.']
                self.assertEqual(set(counts), set(colors[ACTORS.index(actor)]))
            offset += length
        globe = earth(False, False)
        for y in range(10):
            row = [(byte >> shift) & 3 for byte in globe[32*y:32*(y+1)]
                   for shift in (6, 4, 2, 0)]
            inside = [x for x in range(128)
                      if (x-64)**2 * 100 + (9-y)**2 * 900 <= 90_000]
            self.assertEqual((row[inside[0]], row[inside[-1]]), (0, 0))
            self.assertTrue(all(row[x] == 2 for x in range(128) if x not in inside))

    def test_alternate_pmode3_uses_all_three_inks_in_every_pose(self):
        primary = pack('pmode3')
        alternate = pack('pmode3', alternate_palette=True)
        offset = 0
        for actor, pose, size in frames():
            end = offset + size * size // 4
            inks = set()
            for normal, trial in zip(primary[offset:end], alternate[offset:end], strict=True):
                for shift in (6, 4, 2, 0):
                    ink = (trial >> shift) & 3
                    inks.add(ink)
                    self.assertEqual(ink == 0, (normal >> shift) & 3 == 2, (actor, pose))
            self.assertEqual(inks, {0, 1, 2, 3}, (actor, pose))
            offset = end

    def test_alternate_pmode3_planet_preserves_its_color_mapping(self):
        mapping = (1, 2, 0, 3)
        for normal, trial in zip(earth(False, False),
                                 earth(False, False, alternate_palette=True), strict=True):
            for shift in (6, 4, 2, 0):
                self.assertEqual((trial >> shift) & 3, mapping[(normal >> shift) & 3])
        self.assertEqual(earth(False, False, alternate_palette=True)[0], 0)

    def test_pmode4_enemy_frames_change_and_keep_the_ship(self):
        original=monochrome_bytes(pack('pmode4',original_colors=True),'pmode4')
        converted=pack('pmode4')
        offset=0
        poses={}
        for actor,pose,size in frames():
            end=offset+size*size//4
            if actor==ACTORS[-1]:
                self.assertEqual(converted[offset:end],original[offset:end])
            else:
                frame=converted[offset:end]
                self.assertTrue(any(frame))
                self.assertNotEqual(frame,original[offset:end])
                self.assertNotIn(frame,poses.setdefault(actor,set()))
                poses[actor].add(frame)
            offset=end
        self.assertEqual(set(poses),set(ACTORS[:-1]))

    def test_crab_artifact_colors_and_face_rim(self):
        art=pack('pmode4')
        for pose in range(4):
            packed=art[pose*64:(pose+1)*64]
            cells=[(byte>>shift)&3 for byte in packed for shift in (6,4,2,0)]
            rows=[cells[i:i+16] for i in range(0,len(cells),16)]
            with self.subTest(pose=pose+1):
                self.assertEqual(set(cells),{0,1,2,3})
                self.assertTrue(all(3 not in row for row in rows[:7]+rows[12:]))
                self.assertEqual(rows[6][5:11],[1]*6)
                self.assertEqual(rows[12][5:11],[1]*6)
                self.assertEqual(rows[10][6:10],[0]*4)
                for row in rows[7:12]:
                    left=row.index(3)
                    right=15-row[::-1].index(3)
                    self.assertEqual((row[left-1],row[right+1]),(1,1))
                blue={(x,y) for y,row in enumerate(rows) for x,ink in enumerate(row) if ink==2}
                self.assertEqual({x//8 for x,_ in blue},{0,1})
                self.assertTrue(all(y<=9 and (x<=5 or x>=10) for x,y in blue))
                for x,y in blue:
                    self.assertTrue(all(rows[ny][nx]!=3 for ny in range(max(0,y-1),y+2)
                                        for nx in range(max(0,x-1),min(16,x+2))))
    def test_pmode4_palette_per_actor(self):
        art = pack('pmode4')
        expected = ({0,1,2,3}, {0,1,2}, {0,1,2}, {0,1,2}, {0,1,2}, {0,1,2,3}, {0,1,3}, {0,3})
        offset = 0
        for actor,pose,size in frames():
            length = size * size // 4
            with self.subTest(actor=actor,pose=pose):
                actual = {byte>>shift&3 for byte in art[offset:offset+length] for shift in (6,4,2,0)}
                self.assertEqual(actual,expected[ACTORS.index(actor)])
            offset += length

    def test_conversion_covers_all_byte_values_and_is_idempotent(self):
        for mode in MODES:
            original=bytes(range(256));converted=monochrome_bytes(original,mode)
            self.assertEqual(monochrome_bytes(converted,mode),converted)
            self.assertEqual(pixels(original,mode.startswith('sg24')),pixels(converted,mode.startswith('sg24')))
    def test_all_shield_alignments_use_the_same_sprite_ink(self):
        for sg,pm4 in [(False,False),(False,True),(True,False)]:
            for phase in range(2 if sg else 4):
                code=''.join(shield(sg,pm4,phase));values=[int(line.split('#')[1])for line in code.splitlines()if 'ora #'in line]
                if sg:self.assertTrue(all(v&0xf0==0xc0 for v in values))
                else:self.assertTrue(all(((v>>shift)&3)in (0,3 if pm4 else 0)for v in values for shift in (6,4,2,0)))
if __name__=='__main__':unittest.main()
