#[cfg(target_os="os9")] extern crate coco_runtime;
fn main(){
 #[cfg(target_os="os9")] {use coco_runtime::os9::basic09::{Error,Math,Real};if Math::log(Real::ZERO)!=Err(Error::Domain)||Math::log10(Real::from_i16(-1).unwrap())!=Err(Error::Domain)||Math::sqrt(Real::from_i16(-1).unwrap())!=Err(Error::Domain)||Math::asin(Real::from_i16(2).unwrap())!=Err(Error::Domain)||Math::acos(Real::from_i16(2).unwrap())!=Err(Error::Domain)||Math::div(Real::ONE,Real::ZERO)!=Err(Error::Domain)||Real::from_f64(f64::INFINITY)!=Err(Error::NonFinite){std::process::exit(9);}}
 #[cfg(not(target_os="os9"))] {if !(0.0f64.ln().is_infinite())||!(-1.0f64).sqrt().is_nan()||!f64::INFINITY.is_infinite(){std::process::exit(9);}}
 println!("PASS:basic09_domains");
}
