"""Exercise runtime Rust unit tests, not assembly text snapshots."""
from pathlib import Path
import subprocess
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[2]

class ServicesTests(unittest.TestCase):
    def test_runtime_contracts(self):
        with tempfile.TemporaryDirectory() as directory:
            binary=Path(directory)/'runtime-tests'
            subprocess.run([str(ROOT/'.tools/bootstrap/bin/rustc'),'--edition=2024','--test',str(ROOT/'crates/coco-runtime/src/lib.rs'),'-o',str(binary)],check=True,capture_output=True)
            subprocess.run([str(binary)],check=True,capture_output=True)
