#![no_std]

#[unsafe(no_mangle)]
pub extern "C" fn bench_run(mut crc: u16) -> u16 {
    for byte in 0u16..256 {
        crc ^= byte << 8;
        for _ in 0u16..8 {
            let high_bit = crc & 0x8000;
            crc <<= 1;
            if high_bit != 0 {
                crc ^= 0x1021;
            }
        }
    }
    crc
}
