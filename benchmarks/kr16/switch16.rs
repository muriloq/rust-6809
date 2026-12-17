#![no_std]

#[unsafe(no_mangle)]
pub extern "C" fn bench_run(mut state: u16) -> u16 {
    for i in 0u16..256 {
        state = match (state ^ i) & 7 {
            0 => state.wrapping_add(17),
            1 => state ^ 0xa55a,
            2 => state.wrapping_mul(3),
            3 => state >> 1,
            4 => state.wrapping_add(i * 257),
            5 => state.rotate_left(3),
            6 => state.wrapping_sub(19),
            _ => state.wrapping_add(state >> 8),
        };
    }
    state
}
