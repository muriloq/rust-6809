#![cfg_attr(target_os = "os9", no_std)]
#![cfg_attr(target_os = "os9", no_main)]
mod basic09;
mod basic09_small_support;
use basic09::{Error, Math, Real};

fn check(selector: u8) -> bool {
    let (input, expected) = match selector {
        0 => ([1, 128, 0, 0, 0], [1, 128, 0, 0, 0]), // Gamma(1) = 1
        1 => ([3, 160, 0, 0, 0], [5, 192, 0, 0, 0]), // Gamma(5) = 24
        2 => ([0, 128, 0, 0, 0], [1, 226, 223, 196, 142]), // Gamma(1/2)
        3 => ([0, 128, 0, 0, 1], [2, 226, 223, 196, 143]), // Gamma(-1/2)
        4 => ([2, 224, 0, 0, 0], [2, 212, 177, 200, 68]), // Gamma(7/2)
        5 => ([1, 192, 0, 0, 1], [2, 151, 63, 216, 94]), // Gamma(-3/2)
        6 => return Math::gamma(Real::ZERO) == Err(Error::Domain),
        7 => return Math::gamma(Real::from_bytes([2, 128, 0, 0, 1])) == Err(Error::Domain),
        _ => return false,
    };
    basic09_small_support::close(Math::gamma(Real::from_bytes(input)), expected)
}

#[cfg(not(target_os = "os9"))]
fn main() { std::process::exit(basic09_small_support::run() as i32); }
