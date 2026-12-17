#![no_std]

#[unsafe(no_mangle)]
pub extern "C" fn step3(a: u16, b: u16, c: u16) -> u16 {
    a.wrapping_add(b) ^ (c << 1) ^ (c >> 7)
}
