#![no_std]

#[unsafe(no_mangle)]
pub extern "C" fn bench_run(seed: u16) -> u16 {
    let mut value = seed;
    let mut checksum = 0u16;
    for i in 0u16..192 {
        value = value.wrapping_add(4051);
        let divisor = (i * 37 + (seed & 255)) % 255 + 1;
        checksum = checksum
            .wrapping_add(value / divisor)
            .wrapping_add((value % divisor) * 17);
    }
    checksum
}
