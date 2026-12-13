#[macro_use]mod support;
fn main(){let d=(support::input() as u32).wrapping_sub(75);let x=f32::from_bits(std::hint::black_box(0x3f800001+d));let y=f32::from_bits(std::hint::black_box(0x3f7ffffe));assert_eq!(x.mul_add(y,-1.0).to_bits(),0xa8800000);support::done("float_fma");}
