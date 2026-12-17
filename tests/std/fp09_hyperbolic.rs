#[macro_use] mod support;
#[cfg(target_arch="mc6809")] extern crate coco_runtime;
#[cfg(not(target_arch="mc6809"))]
#[link(name="m")] unsafe extern "C" { fn sinh(x:f64)->f64; fn cosh(x:f64)->f64; fn tanh(x:f64)->f64; fn asinh(x:f64)->f64; fn acosh(x:f64)->f64; fn atanh(x:f64)->f64; }
fn main(){
 let tag=support::input();let x=(tag as f64-49.0)/2.0;assert_eq!(tag,b'2');
 #[cfg(target_arch="mc6809")] {use coco_runtime::fp09::Fp64;let a=Fp64::new(x);
  assert!((a.sinh().get()-0.5210953054937474).abs()<1e-12);
  assert!((a.cosh().get()-1.1276259652063807).abs()<1e-12);
  assert!((a.tanh().get()-0.46211715726000974).abs()<1e-12);
  assert!((a.sinh().asinh().get()-x).abs()<1e-12);
  assert!((a.cosh().acosh().get()-x).abs()<1e-12);
  assert!((a.tanh().atanh().get()-x).abs()<1e-12);
 }
 #[cfg(not(target_arch="mc6809"))] unsafe {
  assert!((sinh(x)-0.5210953054937474).abs()<1e-12);
  assert!((cosh(x)-1.1276259652063807).abs()<1e-12);
  assert!((tanh(x)-0.46211715726000974).abs()<1e-12);
  assert!((asinh(sinh(x))-x).abs()<1e-12);
  assert!((acosh(cosh(x))-x).abs()<1e-12);
  assert!((atanh(tanh(x))-x).abs()<1e-12);
 }
 support::done("fp09_hyperbolic");
}
