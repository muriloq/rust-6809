#![cfg_attr(target_os = "os9", no_std)]
#![cfg_attr(target_os = "os9", no_main)]
mod basic09;
mod basic09_small_support;
use basic09::{Math, Real};

// Operands arrive via a selector read from the input file, not a constant call.
fn check(selector: u8) -> bool {
    let (x, y, expected) = match selector {
        0 => ([2, 192, 0, 0, 0], [3, 128, 0, 0, 0], [3, 160, 0, 0, 0]), // 3,4 -> 5
        1 => ([2, 192, 0, 0, 1], [3, 128, 0, 0, 0], [3, 160, 0, 0, 0]), // -3,4 -> 5
        2 => ([3, 160, 0, 0, 0], [4, 192, 0, 0, 0], [4, 208, 0, 0, 0]), // 5,12 -> 13
        3 => ([0; 5], [0; 5], [0; 5]),
        4 => ([1, 128, 0, 0, 0], [1, 128, 0, 0, 0], [1, 181, 4, 243, 52]), // 1,1 -> sqrt(2)
        _ => return false,
    };
    basic09_small_support::close(Math::hypot(Real::from_bytes(x), Real::from_bytes(y)), expected)
}

#[cfg(not(target_os = "os9"))]
fn main() { std::process::exit(basic09_small_support::run() as i32); }
