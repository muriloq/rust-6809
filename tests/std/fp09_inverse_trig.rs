#[macro_use] mod support;
#[cfg(target_arch="mc6809")] extern crate coco_runtime;
#[cfg(not(target_arch="mc6809"))]
#[link(name="m")] unsafe extern "C" { fn asin(x:f64)->f64; fn acos(x:f64)->f64; fn atan(x:f64)->f64; fn atan2(y:f64,x:f64)->f64; }
fn main(){
 let tag=support::input();let x=(tag as f64-49.0)/2.0;assert_eq!(tag,b'2');
 #[cfg(target_arch="mc6809")] {use coco_runtime::fp09::Fp64;let a=Fp64::new(x);
  assert!((a.asin().get()-0.5235987755982989).abs()<1e-12);
  assert!((a.acos().get()-1.0471975511965979).abs()<1e-12);
  assert!((a.atan().get()-0.4636476090008061).abs()<1e-12);
  assert!((a.atan2(Fp64::ONE).get()-0.4636476090008061).abs()<1e-12);
 }
 #[cfg(not(target_arch="mc6809"))] unsafe {
  assert!((asin(x)-0.5235987755982989).abs()<1e-12);
  assert!((acos(x)-1.0471975511965979).abs()<1e-12);
  assert!((atan(x)-0.4636476090008061).abs()<1e-12);
  assert!((atan2(x,1.0)-0.4636476090008061).abs()<1e-12);
 }
 support::done("fp09_inverse_trig");
}
