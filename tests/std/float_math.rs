#[macro_use]mod support;
fn main(){let k=support::input() as f32;assert_eq!((k+6.0).sqrt().to_bits(),9f32.to_bits());assert_eq!((k/25.0).powi(3).to_bits(),27f32.to_bits());assert!((1.0f32.sin()-0.84147096).abs()<0.00001);assert!((2.0f64.ln()-0.6931471805599453).abs()<1e-12);assert_eq!((-3.5f32).round(),-4.0);assert_eq!(2.0f64.powf(3.0),8.0);support::done("float_math");}
