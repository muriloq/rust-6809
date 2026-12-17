#[macro_use] mod support;
#[cfg(target_arch="mc6809")] extern crate coco_runtime;
#[cfg(not(target_arch="mc6809"))]
#[link(name="m")] unsafe extern "C" { fn exp(x:f64)->f64; fn exp2(x:f64)->f64; fn expm1(x:f64)->f64; fn log(x:f64)->f64; fn log10(x:f64)->f64; fn log1p(x:f64)->f64; }
fn main(){
 let tag=support::input();let x=(tag as f64-49.0)/2.0;assert_eq!(tag,b'2');
 #[cfg(target_arch="mc6809")] {use coco_runtime::fp09::Fp64;let a=Fp64::new(x);
  assert!((a.exp().get()-1.6487212707001282).abs()<1e-12);
  assert!((a.exp2().get()-1.4142135623730951).abs()<1e-12);
  assert!((a.exp_m1().get()-0.6487212707001282).abs()<1e-12);
  assert!((a.ln().get()+0.6931471805599453).abs()<1e-12);
  assert!((a.log10().get()+0.3010299956639812).abs()<1e-12);
  assert!((a.ln_1p().get()-0.4054651081081644).abs()<1e-12);
 }
 #[cfg(not(target_arch="mc6809"))] unsafe {
  assert!((exp(x)-1.6487212707001282).abs()<1e-12);
  assert!((exp2(x)-1.4142135623730951).abs()<1e-12);
  assert!((expm1(x)-0.6487212707001282).abs()<1e-12);
  assert!((log(x)+0.6931471805599453).abs()<1e-12);
  assert!((log10(x)+0.3010299956639812).abs()<1e-12);
  assert!((log1p(x)-0.4054651081081644).abs()<1e-12);
 }
 support::done("fp09_exp_log");
}
