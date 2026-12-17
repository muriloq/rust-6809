"""Host checks for the OS-independent FP09 Rust facade."""
from pathlib import Path
import os
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]

class Fp09Tests(unittest.TestCase):
    def test_fp09_core(self):
        env=os.environ.copy()
        env["RUSTC"]=str(ROOT / ".tools/bootstrap/bin/rustc")
        env["RUSTDOC"]=str(ROOT / ".tools/bootstrap/bin/rustdoc")
        subprocess.run([
            str(ROOT / ".tools/bootstrap/bin/cargo"), "test",
            "--manifest-path", str(ROOT / "crates/coco-runtime/Cargo.toml"),
            "--lib", "fp09::tests",
        ], cwd=ROOT, env=env, check=True, capture_output=True)

if __name__ == "__main__":
    unittest.main()
