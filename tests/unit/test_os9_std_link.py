import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from os9_std_link import corrected_script


class Layout(unittest.TestCase):
    def test_pinned_regions(self):
        source='''OUTPUT_FORMAT(os9-program-module)
*(.bss .bss.*)
__data_start    = ALIGN(__dp_end, 2);
__bss_start     = __data_start + __data_size;
__heap_start    = __bss_start + __bss_size;
'''
        result=corrected_script(source)
        self.assertIn('OUTPUT_FORMAT(os9-program-module)',result)
        self.assertIn('*(.noinit .noinit.*)',result)
        self.assertIn('ALIGN(__dp_end, ALIGNOF(.data))',result)
        self.assertIn('ALIGN(__data_start + __data_size, ALIGNOF(.bss))',result)
        self.assertIn('ALIGN(__bss_start + __bss_size, ALIGNOF(.heap))',result)

    def test_reject_drift(self):
        with self.assertRaises(ValueError):corrected_script('SECTIONS {}')
