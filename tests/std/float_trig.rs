#[macro_use]mod support;
fn main(){let x=support::input() as f32/75.0;assert!((x.sin()-0.84147096).abs()<0.00001);assert!((x.cos()-0.5403023).abs()<0.00001);support::done("float_trig");}
