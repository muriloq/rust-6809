//! BASIC09-compatible REAL values and mathematical functions for OS-9 Rust.
//!
//! This is a Rust-callable compatibility layer, not an entry into the BASIC09
//! interpreter. It uses the target's bundled software libm and packs/unpacks
//! BASIC09's five-byte REAL representation.
#[cfg_attr(target_os="os9",link(name="coco_math",kind="static",modifiers="-bundle"))]
#[cfg_attr(not(target_os="os9"),link(name="m"))]
unsafe extern "C" {
 fn sin(x:f64)->f64; fn cos(x:f64)->f64; fn tan(x:f64)->f64;
 fn asin(x:f64)->f64; fn acos(x:f64)->f64; fn atan(x:f64)->f64;
 fn exp(x:f64)->f64; fn log(x:f64)->f64; fn log10(x:f64)->f64; fn sqrt(x:f64)->f64;
 fn fabs(x:f64)->f64; fn floor(x:f64)->f64; fn round(x:f64)->f64; fn trunc(x:f64)->f64; fn pow(x:f64,y:f64)->f64;
}

#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum Error { Domain, NonFinite, Overflow, Underflow, IntegerOutOfRange }

/// BASIC09's five-byte REAL encoding: signed 8-bit binary exponent, a 31-bit
/// normalized magnitude, and the sign in the least-significant bit.
/// This is distinct from both IEEE-754 and Color BASIC's packed float.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct Real([u8;5]);
impl Real {
 pub const ZERO:Self=Self([0;5]);
 pub const ONE:Self=Self([1,0x80,0,0,0]);
 pub const PI:Self=Self([2,0xc9,0x0f,0xda,0xa2]);
 pub const E:Self=Self([2,0xad,0xf8,0x54,0x58]);
 pub const fn from_bytes(bytes:[u8;5])->Self{Self(bytes)}
 pub const fn to_bytes(self)->[u8;5]{self.0}
 pub const fn is_zero(self)->bool{self.0[1]==0&&self.0[2]==0&&self.0[3]==0&&self.0[4]&0xfe==0}

 /// Round an IEEE binary64 value to the nearest representable BASIC09 REAL.
 pub fn from_f64(value:f64)->Result<Self,Error>{
  let bits=value.to_bits();let sign=(bits>>63)as u32;
  let encoded_exp=((bits>>52)&0x7ff)as i32;let fraction=bits&0x000f_ffff_ffff_ffff;
  if encoded_exp==0x7ff{return Err(Error::NonFinite);}
  if encoded_exp==0&&fraction==0{return Ok(Self::ZERO);}
  let (significand,unbiased)=if encoded_exp==0{
   let mut sig=fraction;let mut exp=-1022;
   while sig<(1u64<<52){sig<<=1;exp-=1;}
   (sig,exp)
  }else{((1u64<<52)|fraction,encoded_exp-1023)};
  let mut exponent=unbiased+1;
  // Reduce 53 IEEE significand bits to BASIC09's 31, round ties to even.
  let mut mantissa=significand>>22;let remainder=significand&((1u64<<22)-1);
  if remainder>(1u64<<21)||(remainder==(1u64<<21)&&mantissa&1!=0){mantissa+=1;}
  if mantissa==(1u64<<31){mantissa>>=1;exponent+=1;}
  if exponent>127{return Err(Error::Overflow);}
  if exponent< -127{return Err(Error::Underflow);}
  let word=((mantissa as u32)<<1)|sign;
  let bytes=word.to_be_bytes();Ok(Self([exponent as i8 as u8,bytes[0],bytes[1],bytes[2],bytes[3]]))
 }

 /// Convert exactly to binary64; every finite BASIC09 REAL fits in its precision.
 pub fn to_f64(self)->f64{
  if self.is_zero(){return 0.0;}
  let word=u32::from_be_bytes([self.0[1],self.0[2],self.0[3],self.0[4]]);
  let mantissa=word>>1;let exponent=(self.0[0]as i8 as i32)-1;
  let ieee_exp=(exponent+1023)as u64;
  let fraction=((mantissa-(1<<30))as u64)<<22;
  let sign=(word&1)as u64;
  f64::from_bits((sign<<63)|(ieee_exp<<52)|fraction)
 }
 pub fn from_i16(value:i16)->Result<Self,Error>{Self::from_f64(value as f64)}
 pub fn to_i16_trunc(self)->Result<i16,Error>{
  let v=self.to_f64();if v< -32768.0||v>=32768.0{return Err(Error::IntegerOutOfRange);}
  Ok(trunc_i16(v))
 }
}
fn trunc_i16(value:f64)->i16{unsafe{trunc(value) as i16}}

/// BASIC09's built-in mathematical function family, backed by the Rust OS-9
/// sysroot's pure-Rust libm adapters. Trigonometric inputs and results use radians.
pub struct Math;
impl Math {
 fn unary(x:Real,func:unsafe extern "C" fn(f64)->f64)->Result<Real,Error>{
  let result=unsafe{func(x.to_f64())};Real::from_f64(result)
 }
 fn binary(x:Real,y:Real,func:unsafe extern "C" fn(f64,f64)->f64)->Result<Real,Error>{Real::from_f64(unsafe{func(x.to_f64(),y.to_f64())})}
 pub fn add(x:Real,y:Real)->Result<Real,Error>{Real::from_f64(x.to_f64()+y.to_f64())}
 pub fn sub(x:Real,y:Real)->Result<Real,Error>{Real::from_f64(x.to_f64()-y.to_f64())}
 pub fn mul(x:Real,y:Real)->Result<Real,Error>{Real::from_f64(x.to_f64()*y.to_f64())}
 pub fn div(x:Real,y:Real)->Result<Real,Error>{if y.is_zero(){return Err(Error::Domain);}Real::from_f64(x.to_f64()/y.to_f64())}
 pub fn pow(x:Real,y:Real)->Result<Real,Error>{let power=y.to_f64();if x.0[4]&1!=0&&!x.is_zero()&&unsafe{trunc(power)}!=power{return Err(Error::Domain);}Self::binary(x,y,pow)}
 pub fn sin(x:Real)->Result<Real,Error>{Self::unary(x,sin)}
 pub fn cos(x:Real)->Result<Real,Error>{Self::unary(x,cos)}
 pub fn tan(x:Real)->Result<Real,Error>{Self::unary(x,tan)}
 pub fn asin(x:Real)->Result<Real,Error>{if unsafe{fabs(x.to_f64())}>1.0{return Err(Error::Domain);}Self::unary(x,asin)}
 pub fn acos(x:Real)->Result<Real,Error>{if unsafe{fabs(x.to_f64())}>1.0{return Err(Error::Domain);}Self::unary(x,acos)}
 pub fn atan(x:Real)->Result<Real,Error>{Self::unary(x,atan)}
 pub fn exp(x:Real)->Result<Real,Error>{Self::unary(x,exp)}
 pub fn log(x:Real)->Result<Real,Error>{if x.is_zero()||x.0[4]&1!=0{return Err(Error::Domain);}Self::unary(x,log)}
 pub fn log10(x:Real)->Result<Real,Error>{if x.is_zero()||x.0[4]&1!=0{return Err(Error::Domain);}Self::unary(x,log10)}
 pub fn sqrt(x:Real)->Result<Real,Error>{if x.0[4]&1!=0&&!x.is_zero(){return Err(Error::Domain);}Self::unary(x,sqrt)}
 pub fn abs(x:Real)->Result<Real,Error>{let mut r=Self::unary(x,fabs)?;r.0[4]&=0xfe;Ok(r)}
 /// BASIC09 INT: greatest integer less than or equal to the input, as REAL.
 pub fn int(x:Real)->Result<Real,Error>{Self::unary(x,floor)}
 /// BASIC09 FIX rounds to the nearest INTEGER and returns a signed 16-bit value.
 pub fn fix(x:Real)->Result<i16,Error>{
  let rounded=unsafe{round(x.to_f64())};if rounded< -32768.0||rounded>=32768.0{return Err(Error::IntegerOutOfRange);}
  Ok(unsafe{trunc(rounded) as i16})
 }
}
