#![cfg_attr(target_os = "os9", no_std)]
#![cfg_attr(target_os = "os9", no_main)]
mod basic09;
mod basic09_small_support;
use basic09::{Error, Math, Real};

fn check(selector: u8) -> bool {
    let (input, expected) = match selector {
        0 => ([1, 128, 0, 0, 0], [0; 5]), // ln Gamma(1) = 0
        1 => ([3, 160, 0, 0, 0], [2, 203, 101, 59, 228]), // ln Gamma(5) = ln 24
        2 => ([0, 128, 0, 0, 0], [0, 146, 134, 130, 72]), // ln Gamma(1/2)
        3 => ([0, 128, 0, 0, 1], [1, 161, 252, 77, 32]), // ln |Gamma(-1/2)|
        4 => ([2, 224, 0, 0, 0], [1, 153, 185, 128, 196]), // ln Gamma(7/2)
        5 => ([1, 192, 0, 0, 1], [0, 220, 44, 10, 140]), // ln |Gamma(-3/2)|
        6 => return Math::ln_gamma(Real::ZERO) == Err(Error::Domain),
        7 => return Math::ln_gamma(Real::from_bytes([2, 128, 0, 0, 1])) == Err(Error::Domain),
        _ => return false,
    };
    basic09_small_support::close(Math::ln_gamma(Real::from_bytes(input)), expected)
}

#[cfg(not(target_os = "os9"))]
fn main() { std::process::exit(basic09_small_support::run() as i32); }
