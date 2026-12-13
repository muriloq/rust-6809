#[macro_use]mod support;
fn main(){let x=support::input() as f64/75.0+1.0;assert!((x.ln()-0.6931471805599453).abs()<1e-12);support::done("float_log");}
