#![no_std]

#[unsafe(no_mangle)]
pub extern "C" fn bench_run(seed: u16) -> u16 {
    let mut value = (seed & 2047) as i16 - 1024;
    let mut checksum = 0u16;
    for i in 0i16..128 {
        let delta = (i * 37) % 101 - 50;
        if value < 0 {
            value += 97 + delta;
        } else {
            value -= 89 + delta;
        }
        checksum = checksum.wrapping_add(value as u16);
    }
    checksum
}
