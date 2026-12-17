#![no_std]

#[unsafe(no_mangle)]
pub extern "C" fn bench_run(mut a: u16) -> u16 {
    let mut b = 257u16;
    let mut checksum = 0u16;
    for _ in 0u16..256 {
        a = a.wrapping_add(4051);
        b = b.wrapping_add(257);
        checksum = checksum.wrapping_add(a.wrapping_mul(b));
    }
    checksum
}
