#[macro_use]mod support;
fn main(){let k=support::input() as usize;let bits=[0x7fc00000u32,0x7f800000,0xff800000,0xc0300000];let signed=[0i32,i32::MAX,i32::MIN,-2];let unsigned=[0u32,u32::MAX,0,0];for n in 0..4{let i=(k+n)&3;let f=f32::from_bits(std::hint::black_box(bits[i]));assert_eq!(f as i32,signed[i]);assert_eq!(f as u32,unsigned[i]);}support::done("float_cast");}
