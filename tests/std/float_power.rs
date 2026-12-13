#[macro_use]mod support;
fn main(){let n=support::input() as f64/25.0;assert_eq!(2.0f64.powf(n).to_bits(),8f64.to_bits());support::done("float_power");}
