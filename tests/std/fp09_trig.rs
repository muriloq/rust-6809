#[macro_use] mod support;
#[cfg(target_arch="mc6809")] extern crate coco_runtime;
#[cfg(not(target_arch="mc6809"))]
#[link(name="m")] unsafe extern "C" { fn sin(x:f64)->f64; fn cos(x:f64)->f64; fn tan(x:f64)->f64; }
fn main(){
 let tag=support::input();let x=(tag as f64-49.0)/2.0;assert_eq!(tag,b'2');
 #[cfg(target_arch="mc6809")] {use coco_runtime::fp09::Fp64;let a=Fp64::new(x);
  assert!((a.sin().get()-0.479425538604203).abs()<1e-12);
  assert!((a.cos().get()-0.8775825618903728).abs()<1e-12);
  assert!((a.tan().get()-0.5463024898437905).abs()<1e-12);
  let(s,c)=a.sin_cos();assert!((s.get()-0.479425538604203).abs()<1e-12);assert!((c.get()-0.8775825618903728).abs()<1e-12);
 }
 #[cfg(not(target_arch="mc6809"))] unsafe {
  assert!((sin(x)-0.479425538604203).abs()<1e-12);
  assert!((cos(x)-0.8775825618903728).abs()<1e-12);
  assert!((tan(x)-0.5463024898437905).abs()<1e-12);
 }
 support::done("fp09_trig");
}
