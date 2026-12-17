//! Portable Rust interface to the MC6839/FP09 floating-point formats.
//!
//! The arithmetic operators deliberately use Rust's IEEE binary32/binary64
//! operations. For this target, add/subtract/multiply/divide lower to the
//! pinned LLVM MC6809 compiler runtime and MC6839 FP09 package; remainder
//! uses the target software `fmod` implementation. No OS-9 calls are
//! made here; DECB and ROM images link the FP09 image statically, while OS-9
//! programs resolve the toolchain's `FPO9` module at startup.
//!
//! Transcendental functions use the pinned pure-Rust `libm` algorithms and
//! need no OS-9 C library. Decimal conversion uses the MC6839's native
//! BINDEC/DECBIN operations and 26-byte unpacked-BCD record.

use core::cmp::Ordering;
use core::ops::{Add, Div, Mul, Neg, Rem, Sub};

/// Length of an MC6839 BCD record.
pub const BCD_RECORD_LEN: usize = 26;

/// MC6839 decimal record: exponent sign, four exponent digits, significand
/// sign, nineteen significand digits, then the fractional-place count.
/// Digits are unpacked (one decimal digit per byte), not packed BCD or ASCII.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Bcd26([u8; BCD_RECORD_LEN]);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BcdError { InvalidPrecision, InvalidRecord, SpecialValue }

impl Bcd26 {
    /// Wrap raw bytes. They are checked before conversion back to FP09.
    pub const fn from_bytes(bytes: [u8; BCD_RECORD_LEN]) -> Self { Self(bytes) }
    pub const fn as_bytes(&self) -> &[u8; BCD_RECORD_LEN] { &self.0 }
    pub const fn into_bytes(self) -> [u8; BCD_RECORD_LEN] { self.0 }
    /// Exponent sign byte: `0` positive, `15` negative, `10..=12` special.
    pub const fn exponent_sign(&self) -> u8 { self.0[0] }
    /// Four unpacked decimal exponent digits, most significant first.
    pub fn exponent_digits(&self) -> &[u8] { &self.0[1..5] }
    /// Significand sign byte: `0` positive or `15` negative.
    pub const fn significand_sign(&self) -> u8 { self.0[5] }
    /// Nineteen unpacked significand digits, most significant first.
    pub fn significand_digits(&self) -> &[u8] { &self.0[6..25] }
    /// Number of significand digits to the right of the decimal point.
    pub const fn fractional_digits(&self) -> u8 { self.0[25] }

    fn validate_finite_input(&self) -> Result<(), BcdError> {
        match self.0[0] {
            0x00 | 0x0f => {}
            0x0a | 0x0b | 0x0c => return Err(BcdError::SpecialValue),
            _ => return Err(BcdError::InvalidRecord),
        }
        if self.0[5] != 0x00 && self.0[5] != 0x0f { return Err(BcdError::InvalidRecord); }
        if self.0[1..5].iter().chain(self.0[6..25].iter()).any(|d| *d > 9) {
            return Err(BcdError::InvalidRecord);
        }
        Ok(())
    }

    /// Convert a finite decimal record with MC6839 DECBIN.
    #[cfg(target_arch = "mc6809")]
    pub fn to_fp32(&self) -> Result<Fp32, BcdError> {
        self.validate_finite_input()?;
        // SAFETY: the input is a complete validated record. The target ABI
        // lowers this large return value to the wrapper's hidden result pointer.
        Ok(Fp32(unsafe { __mc6839_decbin_f32(self.0.as_ptr()) }))
    }

    /// Convert a finite decimal record with MC6839 DECBIN.
    #[cfg(target_arch = "mc6809")]
    pub fn to_fp64(&self) -> Result<Fp64, BcdError> {
        self.validate_finite_input()?;
        // SAFETY: the input is a complete validated record. The target ABI
        // lowers this large return value to the wrapper's hidden result pointer.
        Ok(Fp64(unsafe { __mc6839_decbin_f64(self.0.as_ptr()) }))
    }
}

#[cfg(target_arch = "mc6809")]
unsafe extern "C" {
    fn __mc6839_bindec_f32(bcd: *mut u8, digits: i16, value: f32);
    fn __mc6839_bindec_f64(bcd: *mut u8, digits: i16, value: f64);
    fn __mc6839_bindec_f32_rz(bcd: *mut u8, digits: i16, value: f32);
    fn __mc6839_bindec_f64_rz(bcd: *mut u8, digits: i16, value: f64);
    fn __mc6839_decbin_f32(bcd: *const u8) -> f32;
    fn __mc6839_decbin_f64(bcd: *const u8) -> f64;
}

#[cfg(target_arch = "mc6809")]
fn bindec32(value: f32, digits: u8, truncate: bool) -> Result<Bcd26, BcdError> {
    if !(1..=9).contains(&digits) { return Err(BcdError::InvalidPrecision); }
    let mut bytes = [0; BCD_RECORD_LEN];
    // SAFETY: BINDEC fills exactly 26 bytes and precision is checked.
    unsafe { if truncate { __mc6839_bindec_f32_rz(bytes.as_mut_ptr(), digits as i16, value); }
        else { __mc6839_bindec_f32(bytes.as_mut_ptr(), digits as i16, value); } }
    Ok(Bcd26(bytes))
}

#[cfg(target_arch = "mc6809")]
fn bindec64(value: f64, digits: u8, truncate: bool) -> Result<Bcd26, BcdError> {
    if !(1..=17).contains(&digits) { return Err(BcdError::InvalidPrecision); }
    let mut bytes = [0; BCD_RECORD_LEN];
    // SAFETY: BINDEC fills exactly 26 bytes and precision is checked.
    unsafe { if truncate { __mc6839_bindec_f64_rz(bytes.as_mut_ptr(), digits as i16, value); }
        else { __mc6839_bindec_f64(bytes.as_mut_ptr(), digits as i16, value); } }
    Ok(Bcd26(bytes))
}

/// MC6839 single precision (IEEE binary32) value.
#[derive(Clone, Copy, Default, Debug, PartialEq)]
#[repr(transparent)]
pub struct Fp32(f32);

/// MC6839 double precision (IEEE binary64) value.
#[derive(Clone, Copy, Default, Debug, PartialEq)]
#[repr(transparent)]
pub struct Fp64(f64);

macro_rules! impl_fp {
    ($name:ident, $primitive:ty, $bits:ty, $sin:ident, $cos:ident, $tan:ident,
     $asin:ident, $acos:ident, $atan:ident, $sqrt:ident, $exp:ident, $exp2:ident,
     $expm1:ident, $log:ident, $log2:ident, $log10:ident, $log1p:ident, $pow:ident,
     $atan2:ident, $sinh:ident, $cosh:ident, $tanh:ident, $asinh:ident, $acosh:ident,
     $atanh:ident, $cbrt:ident, $hypot:ident) => {
        impl $name {
            pub const ZERO: Self = Self(0.0);
            pub const ONE: Self = Self(1.0);
            pub const INFINITY: Self = Self(<$primitive>::INFINITY);
            pub const NEG_INFINITY: Self = Self(<$primitive>::NEG_INFINITY);
            pub const NAN: Self = Self(<$primitive>::NAN);

            #[inline] pub const fn new(value: $primitive) -> Self { Self(value) }
            #[inline] pub const fn get(self) -> $primitive { self.0 }
            #[inline] pub const fn from_bits(bits: $bits) -> Self { Self(<$primitive>::from_bits(bits)) }
            #[inline] pub const fn to_bits(self) -> $bits { self.0.to_bits() }
            #[inline] pub const fn is_nan(self) -> bool { self.0.is_nan() }
            #[inline] pub const fn is_infinite(self) -> bool { self.0.is_infinite() }
            #[inline] pub const fn is_finite(self) -> bool { self.0.is_finite() }
            #[inline] pub const fn is_sign_negative(self) -> bool { self.0.is_sign_negative() }
            #[inline] pub fn abs(self) -> Self { Self(self.0.abs()) }
            #[inline] pub fn copysign(self, sign: Self) -> Self { Self(self.0.copysign(sign.0)) }
            #[inline] pub fn partial_cmp(self, rhs: Self) -> Option<Ordering> { self.0.partial_cmp(&rhs.0) }
            /// Sine, with `x` measured in radians.
            #[inline] pub fn sin(self) -> Self { Self(libm::$sin(self.0)) }
            /// Cosine, with `x` measured in radians.
            #[inline] pub fn cos(self) -> Self { Self(libm::$cos(self.0)) }
            /// Tangent, with `x` measured in radians.
            #[inline] pub fn tan(self) -> Self { Self(libm::$tan(self.0)) }
            #[inline] pub fn asin(self) -> Self { Self(libm::$asin(self.0)) }
            #[inline] pub fn acos(self) -> Self { Self(libm::$acos(self.0)) }
            #[inline] pub fn atan(self) -> Self { Self(libm::$atan(self.0)) }
            #[inline] pub fn sqrt(self) -> Self { Self(libm::$sqrt(self.0)) }
            #[inline] pub fn exp(self) -> Self { Self(libm::$exp(self.0)) }
            #[inline] pub fn exp2(self) -> Self { Self(libm::$exp2(self.0)) }
            #[inline] pub fn exp_m1(self) -> Self { Self(libm::$expm1(self.0)) }
            #[inline] pub fn ln(self) -> Self { Self(libm::$log(self.0)) }
            #[inline] pub fn log2(self) -> Self { Self(libm::$log2(self.0)) }
            #[inline] pub fn log10(self) -> Self { Self(libm::$log10(self.0)) }
            #[inline] pub fn ln_1p(self) -> Self { Self(libm::$log1p(self.0)) }
            #[inline] pub fn pow(self, rhs:Self) -> Self { Self(libm::$pow(self.0,rhs.0)) }
            #[inline] pub fn atan2(self, x:Self) -> Self { Self(libm::$atan2(self.0,x.0)) }
            #[inline] pub fn sinh(self) -> Self { Self(libm::$sinh(self.0)) }
            #[inline] pub fn cosh(self) -> Self { Self(libm::$cosh(self.0)) }
            #[inline] pub fn tanh(self) -> Self { Self(libm::$tanh(self.0)) }
            #[inline] pub fn asinh(self) -> Self { Self(libm::$asinh(self.0)) }
            #[inline] pub fn acosh(self) -> Self { Self(libm::$acosh(self.0)) }
            #[inline] pub fn atanh(self) -> Self { Self(libm::$atanh(self.0)) }
            #[inline] pub fn cbrt(self) -> Self { Self(libm::$cbrt(self.0)) }
            #[inline] pub fn hypot(self, rhs:Self) -> Self { Self(libm::$hypot(self.0,rhs.0)) }
            #[inline] pub fn sin_cos(self) -> (Self,Self) {
                (self.sin(),self.cos())
            }
        }

        impl From<$primitive> for $name { #[inline] fn from(value: $primitive) -> Self { Self(value) } }
        impl From<$name> for $primitive { #[inline] fn from(value: $name) -> Self { value.0 } }
        impl Add for $name { type Output=Self; #[inline] fn add(self,rhs:Self)->Self { Self(self.0+rhs.0) } }
        impl Sub for $name { type Output=Self; #[inline] fn sub(self,rhs:Self)->Self { Self(self.0-rhs.0) } }
        impl Mul for $name { type Output=Self; #[inline] fn mul(self,rhs:Self)->Self { Self(self.0*rhs.0) } }
        impl Div for $name { type Output=Self; #[inline] fn div(self,rhs:Self)->Self { Self(self.0/rhs.0) } }
        impl Rem for $name { type Output=Self; #[inline] fn rem(self,rhs:Self)->Self { Self(self.0%rhs.0) } }
        impl Neg for $name { type Output=Self; #[inline] fn neg(self)->Self { Self(-self.0) } }
        impl PartialOrd for $name { #[inline] fn partial_cmp(&self,rhs:&Self)->Option<Ordering> { self.0.partial_cmp(&rhs.0) } }
    };
}

impl_fp!(Fp32, f32, u32, sinf,cosf,tanf,asinf,acosf,atanf,sqrtf,expf,exp2f,expm1f,logf,log2f,log10f,log1pf,powf,atan2f,sinhf,coshf,tanhf,asinhf,acoshf,atanhf,cbrtf,hypotf);
impl_fp!(Fp64, f64, u64, sin,cos,tan,asin,acos,atan,sqrt,exp,exp2,expm1,log,log2,log10,log1p,pow,atan2,sinh,cosh,tanh,asinh,acosh,atanh,cbrt,hypot);

#[cfg(target_arch = "mc6809")]
impl Fp32 {
    /// Convert to MC6839 BCD with 1..=9 significant digits and current rounding.
    pub fn to_bcd(self, digits: u8) -> Result<Bcd26, BcdError> { bindec32(self.0, digits, false) }
    /// Convert to MC6839 BCD with truncation and 1..=9 significant digits.
    pub fn to_bcd_trunc(self, digits: u8) -> Result<Bcd26, BcdError> { bindec32(self.0, digits, true) }
}

#[cfg(target_arch = "mc6809")]
impl Fp64 {
    /// Convert to MC6839 BCD with 1..=17 significant digits and current rounding.
    pub fn to_bcd(self, digits: u8) -> Result<Bcd26, BcdError> { bindec64(self.0, digits, false) }
    /// Convert to MC6839 BCD with truncation and 1..=17 significant digits.
    pub fn to_bcd_trunc(self, digits: u8) -> Result<Bcd26, BcdError> { bindec64(self.0, digits, true) }
}

/// Indicates which IEEE precision is available from the linked FP09 runtime.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Precision { Binary32, Binary64 }

/// Runtime selection used by the LLVM MC6809 toolchain.
///
/// This is descriptive only: the link driver includes `Float09.bin` for
/// freestanding/DECB targets and uses the `FPO9` OS-9 module for OS-9.
pub const fn target_precision() -> &'static [Precision] {
    &[Precision::Binary32, Precision::Binary64]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn binary32_arithmetic_and_boundaries() {
        assert_eq!((Fp32::new(0.5)+Fp32::new(0.5)).get().to_bits(),0x3f80_0000);
        assert_eq!((Fp32::new(-f32::MIN)+Fp32::new(f32::MIN)).get().to_bits(),0);
        assert_eq!((Fp32::new(1.5)*Fp32::new(2.0)).get(),3.0);
        assert_eq!((Fp32::new(7.0)/Fp32::new(2.0)).get(),3.5);
        assert_eq!((Fp32::new(7.0)%Fp32::new(2.0)).get(),1.0);
    }

    #[test]
    fn binary64_arithmetic_and_special_values() {
        assert_eq!((Fp64::new(1.0)+Fp64::new(2.0)).get().to_bits(),3.0f64.to_bits());
        assert_eq!((Fp64::new(-3.0)*Fp64::new(0.5)).get(),-1.5);
        assert_eq!((Fp64::new(1.0)/Fp64::ZERO).get(),f64::INFINITY);
        assert!((Fp64::ZERO/Fp64::ZERO).is_nan());
        assert_eq!(Fp64::NEG_INFINITY.partial_cmp(Fp64::ZERO),Some(Ordering::Less));
        assert_eq!(Fp64::NAN.partial_cmp(Fp64::ZERO),None);
    }

    #[test]
    fn raw_bits_preserve_sign_and_payload() {
        let qnan=Fp32::from_bits(0x7fc1_2345);
        assert!(qnan.is_nan());
        assert_eq!(qnan.to_bits(),0x7fc1_2345);
        assert!(Fp64::from_bits(0x8000_0000_0000_0000).is_sign_negative());
    }

    #[test]
    fn bcd_record_layout_and_validation() {
        let mut bytes = [0u8; BCD_RECORD_LEN];
        bytes[1..5].copy_from_slice(&[0, 0, 1, 2]);
        bytes[5] = 0x0f;
        bytes[6..11].copy_from_slice(&[1, 2, 3, 4, 5]);
        bytes[25] = 2;
        let record = Bcd26::from_bytes(bytes);
        assert_eq!(record.as_bytes().len(), 26);
        assert_eq!(record.exponent_sign(), 0);
        assert_eq!(record.exponent_digits(), &[0, 0, 1, 2]);
        assert_eq!(record.significand_sign(), 0x0f);
        assert_eq!(record.significand_digits()[..5], [1, 2, 3, 4, 5]);
        assert_eq!(record.fractional_digits(), 2);
        assert_eq!(record.into_bytes(), bytes);
        assert_eq!(record.validate_finite_input(), Ok(()));
        let mut malformed = bytes;
        malformed[9] = 0x12;
        assert_eq!(Bcd26::from_bytes(malformed).validate_finite_input(), Err(BcdError::InvalidRecord));
        let mut special = bytes;
        special[0] = 0x0a;
        assert_eq!(Bcd26::from_bytes(special).validate_finite_input(), Err(BcdError::SpecialValue));
    }

    #[test]
    fn binary64_transcendentals_match_reference_values() {
        let pi=core::f64::consts::PI;
        assert!((Fp64::new(pi/6.0).sin().get()-0.5).abs()<1e-15);
        assert!((Fp64::new(pi/3.0).cos().get()-0.5).abs()<1e-15);
        assert!((Fp64::new(pi/4.0).tan().get()-1.0).abs()<1e-15);
        assert!((Fp64::new(0.5).asin().get()-pi/6.0).abs()<1e-15);
        assert!((Fp64::new(0.5).acos().get()-pi/3.0).abs()<1e-15);
        assert!((Fp64::new(1.0).atan2(Fp64::new(1.0)).get()-pi/4.0).abs()<1e-15);
        assert!((Fp64::ONE.exp().get()-core::f64::consts::E).abs()<1e-15);
        assert!((Fp64::new(core::f64::consts::E).ln().get()-1.0).abs()<1e-15);
        assert!((Fp64::new(100.0).log10().get()-2.0).abs()<1e-15);
        assert_eq!(Fp64::new(8.0).exp2().get(),256.0);
        assert_eq!(Fp64::new(2.0).pow(Fp64::new(10.0)).get(),1024.0);
        assert!((Fp64::new(2.0).sqrt().get()-core::f64::consts::SQRT_2).abs()<1e-15);
        assert_eq!(Fp64::new(3.0).hypot(Fp64::new(4.0)).get(),5.0);
        assert!((Fp64::new(1.0).sinh().asinh().get()-1.0).abs()<1e-15);
        assert!((Fp64::new(2.0).cosh().acosh().get()-2.0).abs()<1e-15);
        assert!((Fp64::new(0.25).tanh().atanh().get()-0.25).abs()<1e-15);
        assert_eq!(Fp64::new(27.0).cbrt().get(),3.0);
    }

    #[test]
    fn binary32_transcendentals_and_domain_values() {
        assert!((Fp32::new(core::f32::consts::FRAC_PI_2).sin().get()-1.0).abs()<1e-6);
        assert!((Fp32::new(0.5).asin().sin().get()-0.5).abs()<1e-6);
        assert_eq!(Fp32::new(-1.0).sqrt().is_nan(),true);
        assert_eq!(Fp32::new(2.0).ln_1p().get(),3.0f32.ln());
        let (s,c)=Fp32::new(0.5).sin_cos();
        assert_eq!(s.to_bits(),Fp32::new(0.5).sin().to_bits());
        assert_eq!(c.to_bits(),Fp32::new(0.5).cos().to_bits());
    }
}
