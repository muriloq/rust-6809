#[macro_use] mod support;
#[cfg(target_arch="mc6809")] extern crate coco_runtime;
#[cfg(not(target_arch="mc6809"))] #[link(name="m")] unsafe extern "C" { fn hypot(x:f64,y:f64)->f64; }
fn main(){let t=support::input();assert_eq!(t,b'2');let x=(t as f64-49.0)/2.0+1.0;
 #[cfg(target_arch="mc6809")] {use coco_runtime::fp09::Fp64;assert!((Fp64::new(x).hypot(Fp64::ONE).get()-1.8027756377319946).abs()<1e-12);}
 #[cfg(not(target_arch="mc6809"))] unsafe {assert!((hypot(x,1.0)-1.8027756377319946).abs()<1e-12);}
 support::done("fp09_hypot");}
