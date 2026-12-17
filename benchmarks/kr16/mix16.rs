#![no_std]

#[unsafe(no_mangle)]
pub extern "C" fn bench_run(mut state: u16) -> u16 {
    for _ in 0u16..1024 {
        state ^= state << 7;
        state ^= state >> 9;
        state = state.wrapping_add(0x9e37);
    }
    state
}
