#[cfg(target_os="os9")] extern crate coco_runtime;
fn main(){
 #[cfg(target_os="os9")]
 let actual={use coco_runtime::os9::basic09::{Math,Real};let x=Real::from_f64(2.0).unwrap();Math::pow(x,Real::from_f64(3.0).unwrap()).unwrap().to_f64()};
 #[cfg(not(target_os="os9"))]
 let actual={let x=2.0f64;x.powf(3.0)};
 if (actual-(8.0f64)).abs()>=0.0000001{std::process::exit(9);}
 println!("PASS:basic09_pow");
}
