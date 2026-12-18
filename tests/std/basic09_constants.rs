#[cfg(target_os="os9")] extern crate coco_runtime;
fn main(){
 #[cfg(target_os="os9")] {use coco_runtime::os9::basic09::Real;if Real::ZERO.to_bytes()!=[0,0,0,0,0]||Real::ONE.to_bytes()!=[1,0x80,0,0,0]||Real::PI.to_bytes()!=[2,0xc9,0x0f,0xda,0xa2]||Real::E.to_bytes()!=[2,0xad,0xf8,0x54,0x58]{std::process::exit(9);}}
 #[cfg(not(target_os="os9"))] {if core::f64::consts::PI<3.14159265||core::f64::consts::PI>3.14159266||core::f64::consts::E<2.71828182||core::f64::consts::E>2.71828184{std::process::exit(9);}}
 println!("PASS:basic09_constants");
}
