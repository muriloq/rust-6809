#[cfg(target_os="os9")] extern crate coco_runtime;
fn main(){
 #[cfg(target_os="os9")] {use coco_runtime::os9::basic09::{Math,Real};let a=Real::from_f64(1.25).unwrap();let b=Real::from_f64(2.5).unwrap();if Math::add(a,b).unwrap().to_f64()!=3.75||Math::sub(a,b).unwrap().to_f64()!=-1.25||Math::mul(Real::from_f64(1.5).unwrap(),Real::from_f64(2.0).unwrap()).unwrap().to_f64()!=3.0||Math::div(Real::from_f64(7.0).unwrap(),Real::from_f64(2.0).unwrap()).unwrap().to_f64()!=3.5||Real::from_i16(-1234).unwrap().to_i16_trunc()!=Ok(-1234){std::process::exit(9);}}
 #[cfg(not(target_os="os9"))] {if 1.25f64+2.5!=3.75||1.25f64-2.5!=-1.25||1.5f64*2.0!=3.0||7.0f64/2.0!=3.5||(-1234.9f64)as i16!=-1234{std::process::exit(9);}}
 println!("PASS:basic09_arithmetic");
}
