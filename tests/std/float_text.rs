#[macro_use]mod support;
fn main(){let k=support::input();let s=format!("{}.5",k);let x=s.parse::<f32>().unwrap();assert_eq!(x.to_bits(),75.5f32.to_bits());assert!("wrong".parse::<f32>().is_err());support::done("float_text");}
