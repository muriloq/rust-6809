#[cfg(target_os="os9")] extern crate coco_runtime;
#[cfg(not(target_os="os9"))] #[link(name="m")] unsafe extern "C" {fn erf(x:f64)->f64;fn erfc(x:f64)->f64;}
fn main(){
 let mut input=[0u8;1];std::io::Read::read_exact(&mut std::io::stdin(),&mut input).unwrap();
 #[cfg(target_os="os9")]
 let actual={use coco_runtime::os9::basic09::{Math,Real};let x=Real::from_i16(input[0] as i8 as i16).unwrap();Math::erfc(x).unwrap().to_f64()};
 #[cfg(not(target_os="os9"))]
 let actual={let x=input[0] as i8 as f64;unsafe{erfc(x)}};
 if (actual-(0.15729920705028513f64)).abs()>=0.0000001{std::process::exit(9);}
 println!("PASS:basic09_erfc");
}
