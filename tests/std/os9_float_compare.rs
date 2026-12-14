#[macro_use]mod support;
const PAIRS32:&[(u32,u32,u8)]=&[
 (0,0x80000000,41),(0xbf800000,0,14),(0x3f800000,0,50),
 (0xff800000,0xff7fffff,14),(0xff7fffff,0xbf800000,14),
 (1,0,50),(0x80000001,0x80000000,14),(0x7f7fffff,0x7f800000,14),
 (0x7f800000,0x7f800000,41),(0xff800000,0xff800000,41),
 (0x7fc00001,0,2),(0,0xffc00001,2),(0x7f800001,0xff800000,2),
];
const PAIRS64:&[(u64,u64,u8)]=&[
 (0,0x8000000000000000,41),(0xbff0000000000000,0,14),(0x3ff0000000000000,0,50),
 (0xfff0000000000000,0xffefffffffffffff,14),(0xffefffffffffffff,0xbff0000000000000,14),
 (1,0,50),(0x8000000000000001,0x8000000000000000,14),(0x7fefffffffffffff,0x7ff0000000000000,14),
 (0x7ff0000000000000,0x7ff0000000000000,41),(0xfff0000000000000,0xfff0000000000000,41),
 (0x7ff8000000000001,0,2),(0,0xfff8000000000001,2),(0x7ff0000000000001,0xfff0000000000000,2),
];
fn main(){
 let noise=support::input().wrapping_sub(75);
 for &(x,y,expected) in PAIRS32{
  let a=f32::from_bits(x^(noise as u32));let b=f32::from_bits(y^(noise as u32));
  let mask=(a==b)as u8|(((a!=b)as u8)<<1)|(((a<b)as u8)<<2)|(((a<=b)as u8)<<3)|(((a>b)as u8)<<4)|(((a>=b)as u8)<<5);
  assert_eq!(mask,expected);assert_eq!((-a).to_bits(),(x^(noise as u32))^0x80000000);assert_eq!(a.abs().to_bits(),(x^(noise as u32))&0x7fffffff);
 }
 for &(x,y,expected) in PAIRS64{
  let a=f64::from_bits(x^(noise as u64));let b=f64::from_bits(y^(noise as u64));
  let mask=(a==b)as u8|(((a!=b)as u8)<<1)|(((a<b)as u8)<<2)|(((a<=b)as u8)<<3)|(((a>b)as u8)<<4)|(((a>=b)as u8)<<5);
  assert_eq!(mask,expected);assert_eq!((-a).to_bits(),(x^(noise as u64))^0x8000000000000000);assert_eq!(a.abs().to_bits(),(x^(noise as u64))&0x7fffffffffffffff);
 }
 support::done("os9_float_compare");
}
