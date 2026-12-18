#[cfg(target_os="os9")] extern crate coco_runtime;
fn main(){
 #[cfg(target_os="os9")]
 let actual={use coco_runtime::os9::basic09::{Math,Real};let x=Real::from_f64(0.5).unwrap();Math::asin(x).unwrap().to_f64()};
 #[cfg(not(target_os="os9"))]
 let actual={let x=0.5f64;x.asin()};
 if (actual-(0.5235987755982989f64)).abs()>=0.0000001{std::process::exit(9);}
 println!("PASS:basic09_asin");
}
