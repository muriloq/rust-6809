"""Unit-check BASIC09's distinct five-byte REAL encoding."""
from pathlib import Path
import json
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]

class Basic09RealTests(unittest.TestCase):
    def test_encoding_conversion_and_range(self):
        source = f'''\
#[path = {json.dumps(str(ROOT / 'crates/coco-runtime/src/os9/basic09.rs'))}]
mod basic09;
#[test] fn values() {{
 use basic09::{{Error, Real}};
 assert_eq!(Real::ZERO.to_bytes(), [0,0,0,0,0]);
 assert_eq!(Real::ONE.to_bytes(), [1,0x80,0,0,0]);
 assert_eq!(Real::PI.to_bytes(), [2,0xc9,0x0f,0xda,0xa2]);
 assert_eq!(Real::E.to_bytes(), [2,0xad,0xf8,0x54,0x58]);
 for (value, packed) in [(1.0,[1,0x80,0,0,0]),(-1.0,[1,0x80,0,0,1]),
                         (core::f64::consts::PI,[2,0xc9,0x0f,0xda,0xa2]),
                         (core::f64::consts::E,[2,0xad,0xf8,0x54,0x58])] {{
   let real=Real::from_f64(value).unwrap();assert_eq!(real.to_bytes(),packed);
   assert!((real.to_f64()-value).abs()<1e-8);
 }}
 assert_eq!(Real::from_f64(f64::INFINITY),Err(Error::NonFinite));
 assert_eq!(Real::from_f64(2.0f64.powi(127)),Err(Error::Overflow));
 assert_eq!(Real::from_f64(2.0f64.powi(-129)),Err(Error::Underflow));
 assert_eq!(Real::from_i16(-1234).unwrap().to_i16_trunc(),Ok(-1234));
}}
'''
        with tempfile.TemporaryDirectory() as directory:
            wrapper = Path(directory) / 'basic09_real.rs'
            binary = Path(directory) / 'basic09-real-tests'
            wrapper.write_text(source)
            subprocess.run([str(ROOT / '.tools/bootstrap/bin/rustc'), '--edition=2024', '--test', str(wrapper), '-o', str(binary)], cwd=ROOT, check=True, capture_output=True)
            subprocess.run([str(binary)], cwd=ROOT, check=True, capture_output=True)

if __name__ == '__main__': unittest.main()
