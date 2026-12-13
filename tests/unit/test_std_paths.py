"""Source locations must remain useful and independent of checkout path length."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools'))
from std_paths import remap_paths


class StdSourceLocations(unittest.TestCase):
    def test_real_compiler_nested_sources_are_relocatable(self):
        with tempfile.TemporaryDirectory() as name:
            parent = Path(name)
            outputs = []
            for checkout in ['short', 'a-much-longer-checkout-name-with-a-different-location']:
                root = parent/checkout
                source = root/'application'
                source.mkdir(parents=True)
                (source/'main.rs').write_text('mod nested; fn main(){println!("{}|{}",file!(),nested::location());}\n')
                (source/'nested.rs').write_text('pub fn location()-> &\'static str {file!()}\n')
                exe = root/'check'
                subprocess.run([str(ROOT/'.tools/bootstrap/bin/rustc'), '--edition=2024',
                                *remap_paths(root,application_sources=source),
                                str(source/'main.rs'), '-o', str(exe)],check=True,capture_output=True)
                outputs.append(subprocess.check_output([str(exe)],text=True).strip())
            self.assertEqual(outputs, ['app/main.rs|app/nested.rs']*2)
