// The double-precision routines have their own executable to respect 64 KiB.
#[macro_use] mod support;
fn main() {
    let k = support::input() as f64;
    let two = (k - 25.0) / 25.0;
    let three = k / 25.0;
    assert!((two.ln() - 0.6931471805599453).abs() < 1e-12);
    assert_eq!(two.powf(three), 8.0);
    support::done("float_math_runtime64");
}
