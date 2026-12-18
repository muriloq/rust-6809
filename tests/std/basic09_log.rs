#[cfg(target_os="os9")] extern crate coco_runtime;
fn main(){
 #[cfg(target_os="os9")]
 let actual={use coco_runtime::os9::basic09::{Math,Real};let x=Real::from_f64(2.0).unwrap();Math::log(x).unwrap().to_f64()};
 #[cfg(not(target_os="os9"))]
 let actual={let x=2.0f64;x.ln()};
 if (actual-(0.6931471805599453f64)).abs()>=0.0000001{std::process::exit(9);}
 println!("PASS:basic09_log");
}
