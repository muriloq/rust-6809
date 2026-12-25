#!/usr/bin/env python3
"""Check exact byte ranges, quoted records, UTF-8 and translation indexes."""
import csv
import io
import unittest
from pathlib import Path
from tiny_adventure_index import index_story, rust_index, validate_vault

ROOT = Path(__file__).resolve().parents[1]


def records(data):
    return list(csv.reader(io.StringIO(data.decode('utf-8'), newline=''), delimiter=';'))


class StoryIndexTests(unittest.TestCase):
    def check_blocks(self, data):
        expected = []
        for number, row in enumerate(records(data), 1):
            if row and row[0].strip() == 'SITUATION':
                expected.append((number, []))
            if expected:
                expected[-1][1].append(row)
        entries = index_story(data)
        self.assertEqual(len(entries), len(expected))
        for entry, (image, rows) in zip(entries, expected):
            block = data[entry['offset']:entry['offset'] + entry['length']]
            self.assertEqual(records(block), rows)
            self.assertEqual(entry['image'], image)
            self.assertEqual(entry['tag'], rows[0][1].strip())
            self.assertEqual(entry['options'], [row[1].strip() for row in rows[1:] if row and row[0].strip() == 'OPTION'])
        return entries

    def test_both_real_stories(self):
        english = (ROOT/'examples/goblin/assets/story.csv').read_bytes()
        portuguese = (ROOT/'examples/goblin/assets/story.pt-BR.csv').read_bytes()
        for data in [english, portuguese]:
            entries = self.check_blocks(data)
            self.assertEqual(len(entries), 17)
            self.assertEqual(entries[-1]["tag"], "VAULT")
            validate_vault(entries)
        source, indexes = rust_index(english, portuguese)
        self.assertIn('STORY_INDEX', source)
        self.assertIn('options:&[1]', source)
        self.assertIn('options:&[255,255]', source)
        self.assertIn('offset:[', source)
        self.assertIn('length:[', source)
        self.assertEqual(len(indexes), 2)
        self.assertNotEqual(indexes[0][2]['offset'], indexes[1][2]['offset'])

    def test_utf8_crlf_quoted_multiline_and_no_final_newline(self):
        data = ('TYPE;TAG;TEXT;LIFE\r\n'
                'SITUATION;A;"Olá; \'amigo\'\r\nsegunda linha";0\r\n'
                'OPTION;B;"Diga ""sim""";\r\n'
                'SITUATION;B;Crustáceos!;0').encode('utf-8')
        entries = self.check_blocks(data)
        self.assertEqual([e['image'] for e in entries], [2, 4])

    def test_vault_rejects_missing_or_reordered_options(self):
        for options in (["DISK2"], ["BASIC", "DISK2"]):
            with self.assertRaisesRegex(ValueError, "VAULT requires DISK2 and BASIC"):
                validate_vault([{"tag": "VAULT", "options": options}])

    def test_single_scene(self):
        self.check_blocks(b'TYPE;TAG;TEXT;LIFE\nSITUATION;A;Text;0')

    def test_invalid_indexes(self):
        with self.assertRaises(ValueError):
            index_story(b'')
        with self.assertRaises(ValueError):
            index_story(b'X'*65536)
        with self.assertRaises(ValueError):
            index_story(b'TYPE;TAG;TEXT;LIFE\n')
        with self.assertRaises(ValueError):
            index_story(b'TYPE;TAG;TEXT;LIFE\nSITUATION;A;x;0\nSITUATION;A;y;0')
        with self.assertRaises(ValueError):
            rust_index(b'TYPE;TAG;TEXT;LIFE\nSITUATION;A;x;0',
                       b'TYPE;TAG;TEXT;LIFE\nSITUATION;B;x;0')


if __name__ == '__main__':
    unittest.main()
