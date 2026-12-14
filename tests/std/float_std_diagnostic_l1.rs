extern crate l1_float_std_transport as support;
fn main(){let k=support::input();support::expect_bits(10,(k as u64)<<56,0x8000_0000_0000_0000);}
