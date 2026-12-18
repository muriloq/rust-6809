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
            compiler=str(ROOT/'.tools/bootstrap/bin/rustc')
            libm=Path(directory)/'liblibm.rlib'
            subprocess.run([compiler,'--edition=2021','--crate-type=rlib','--crate-name=libm','-Copt-level=2',str(ROOT/'.sources/rust/library/compiler-builtins/libm/src/lib.rs'),'-o',str(libm)],check=True,capture_output=True)
            subprocess.run([compiler,'--edition=2024','--test','--extern=libm='+str(libm),str(ROOT/'crates/coco-runtime/src/lib.rs'),'-o',str(binary)],check=True,capture_output=True)
            subprocess.run([str(binary)],check=True,capture_output=True)
