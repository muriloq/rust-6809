#[macro_use]mod support;
fn main(){let k=support::input();assert_eq!(format!("{:.2}",k as f32+0.5),"75.50");support::done("float_format");}
