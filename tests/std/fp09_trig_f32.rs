#[macro_use] mod support;
#[cfg(target_arch="mc6809")] extern crate coco_runtime;
#[cfg(not(target_arch="mc6809"))] #[link(name="m")] unsafe extern "C" { fn sinf(x:f32)->f32; fn cosf(x:f32)->f32; }
fn main(){let t=support::input();assert_eq!(t,b'2');let x=(t as f32-49.0)/2.0;
 #[cfg(target_arch="mc6809")] {use coco_runtime::fp09::Fp32;let a=Fp32::new(x);
  assert!((a.sin().get()-0.47942554).abs()<1e-6);assert!((a.cos().get()-0.87758256).abs()<1e-6);
 }
 #[cfg(not(target_arch="mc6809"))] unsafe {
  assert!((sinf(x)-0.47942554).abs()<1e-6);assert!((cosf(x)-0.87758256).abs()<1e-6);
 }
 support::done("fp09_trig_f32");}
