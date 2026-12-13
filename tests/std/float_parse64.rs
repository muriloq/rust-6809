#[macro_use]mod support;
fn main(){let k=support::input();let text=format!("-{}.25",k);assert_eq!(text.parse::<f64>().unwrap().to_bits(),(-75.25f64).to_bits());support::done("float_parse64");}
