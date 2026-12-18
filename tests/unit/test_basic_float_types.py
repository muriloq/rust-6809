"""Host-side invariants for the packed Color BASIC float value type."""
from pathlib import Path
import subprocess
import tempfile
import unittest
import json

ROOT = Path(__file__).resolve().parents[2]


class BasicFloatTypeTests(unittest.TestCase):
    def test_packed_layout_helpers(self):
        source = f'''\
mod critical {{
    pub fn with<R>(f: impl FnOnce(()) -> R) -> R {{ f(()) }}
    pub fn masks() -> u8 {{ 0 }}
}}
#[path = {json.dumps(str(ROOT / 'crates/coco-runtime/src/basic.rs'))}]
mod basic;
#[unsafe(no_mangle)] extern "C" fn coco_basic_putc(_: u8) {{}}
#[unsafe(no_mangle)] extern "C" fn coco_basic_poll() -> u8 {{ 0 }}
#[unsafe(no_mangle)] extern "C" fn coco_basic_joysticks(_: *mut u8) {{}}
#[unsafe(no_mangle)] extern "C" fn coco_basic_fp_from_i16(_: *mut u8) {{}}
#[unsafe(no_mangle)] extern "C" fn coco_basic_fp_to_i16(_: *const u8) -> i16 {{ 0 }}
#[unsafe(no_mangle)] extern "C" fn coco_basic_fp_binary(_: *mut u8) {{}}
#[unsafe(no_mangle)] extern "C" fn coco_basic_fp_unary(_: *mut u8) {{}}
'''
        with tempfile.TemporaryDirectory() as directory:
            wrapper = Path(directory) / "basic_float_tests.rs"
            binary = Path(directory) / "basic-float-tests"
            wrapper.write_text(source)
            subprocess.run(
                [str(ROOT / ".tools/bootstrap/bin/rustc"), "--edition=2024", "--test", str(wrapper), "-o", str(binary)],
                cwd=ROOT, check=True, capture_output=True,
            )
            subprocess.run([str(binary)], cwd=ROOT, check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
