#![no_std]

#[inline(never)]
#[unsafe(no_mangle)]
pub extern "C" fn gcdcalc(a: u16, b: u16) -> u16 {
    if b == 0 {
        a
    } else {
        gcdcalc(b, a % b)
    }
}
