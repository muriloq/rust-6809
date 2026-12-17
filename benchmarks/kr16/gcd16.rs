#![no_std]

unsafe extern "C" {
    fn gcdcalc(a: u16, b: u16) -> u16;
}

#[unsafe(no_mangle)]
pub extern "C" fn bench_run(seed: u16) -> u16 {
    let mut checksum = 0u16;
    for i in 0u16..64 {
        let a = seed.wrapping_add(i * 257);
        let b = i * 37 + 1;
        // The recursive implementation lives in a separate Rust object.
        checksum = checksum.wrapping_add(unsafe { gcdcalc(a, b) });
    }
    checksum
}
