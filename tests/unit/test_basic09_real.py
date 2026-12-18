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
#[test] fn transcendental_values_and_domains() {{
 use basic09::{{Error,Math,Real}};
 let r=|x:f64|Real::from_f64(x).unwrap();
 let close=|actual:Result<Real,Error>,expected:f64|assert!((actual.unwrap().to_f64()-expected).abs()<1.0e-7);
 close(Math::sin(r(1.0)),0.8414709848078965);
 close(Math::cos(r(1.0)),0.5403023058681398);
 close(Math::atan2(r(1.0),r(1.0)),core::f64::consts::FRAC_PI_4);
 close(Math::sinh(r(1.0)),1.1752011936438014);
 close(Math::cosh(r(1.0)),1.5430806348152437);
 close(Math::tanh(r(1.0)),0.7615941559557649);
 close(Math::asinh(r(1.0)),0.881373587019543);
 close(Math::acosh(r(2.0)),1.3169578969248166);
 close(Math::atanh(r(0.5)),0.5493061443340548);
 close(Math::exp2(r(3.0)),8.0);
 close(Math::exp_m1(r(1.0)),1.718281828459045);
 close(Math::log2(r(8.0)),3.0);
 close(Math::ln_1p(r(1.0)),core::f64::consts::LN_2);
 close(Math::cbrt(r(-8.0)),-2.0);
 close(Math::hypot(r(3.0),r(4.0)),5.0);
 close(Math::erf(r(1.0)),0.8427007929497149);
 close(Math::erfc(r(1.0)),0.15729920705028513);
 close(Math::gamma(r(5.0)),24.0);
 close(Math::ln_gamma(r(5.0)),3.1780538303479458);
 close(Math::gamma(r(0.5)),core::f64::consts::PI.sqrt());
 close(Math::gamma(r(-0.5)),-2.0*core::f64::consts::PI.sqrt());
 close(Math::ln_gamma(r(-0.5)),1.2655121234846454);
 let (s,c)=Math::sin_cos(r(1.0)).unwrap();
 assert!((s.to_f64()-0.8414709848078965).abs()<1.0e-7);
 assert!((c.to_f64()-0.5403023058681398).abs()<1.0e-7);
 assert_eq!(Math::acosh(r(0.5)),Err(Error::Domain));
 assert_eq!(Math::atanh(r(1.0)),Err(Error::Domain));
 assert_eq!(Math::ln_1p(r(-1.0)),Err(Error::Domain));
 assert_eq!(Math::gamma(r(0.0)),Err(Error::Domain));
 assert_eq!(Math::ln_gamma(r(-2.0)),Err(Error::Domain));
}}
'''
        with tempfile.TemporaryDirectory() as directory:
            wrapper = Path(directory) / 'basic09_real.rs'
            binary = Path(directory) / 'basic09-real-tests'
            wrapper.write_text(source)
            subprocess.run([str(ROOT / '.tools/bootstrap/bin/rustc'), '--edition=2024', '--test', str(wrapper), '-o', str(binary)], cwd=ROOT, check=True, capture_output=True)
            subprocess.run([str(binary)], cwd=ROOT, check=True, capture_output=True)

if __name__ == '__main__': unittest.main()
