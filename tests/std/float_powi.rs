#[macro_use]mod support;
fn main(){let n=support::input() as i32-73;assert_eq!((-2.0f32).powi(n).to_bits(),4f32.to_bits());assert_eq!((2.0f64).powi(-n).to_bits(),0.25f64.to_bits());support::done("float_powi");}
