// Keep the full math routines reachable under the mixed debug profile.
// Every operand comes from stdin; constant-argument specialization is insufficient.
#[macro_use] mod support;
fn main() {
    let k = support::input() as f64;
    let three = k / 25.0;
    let one = (k - 50.0) / 25.0;
    assert_eq!(((k + 6.0) as f32).sqrt().to_bits(), 9f32.to_bits());
    assert_eq!((three as f32).powi(3).to_bits(), 27f32.to_bits());
    assert!(((one as f32).sin() - 0.84147096).abs() < 0.00001);
    assert_eq!((-((k - 5.0) / 20.0) as f32).round(), -4.0);
    support::done("float_math_runtime");
}
