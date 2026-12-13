#[macro_use]mod support;
fn main(){let d=(support::input() as u64).wrapping_sub(75);let x=f64::from_bits(std::hint::black_box(0x3ff0000000000001+d));let y=f64::from_bits(std::hint::black_box(0x3feffffffffffffe));assert_eq!(x.mul_add(y,-1.0).to_bits(),0xb970000000000000);support::done("float_fma64");}
