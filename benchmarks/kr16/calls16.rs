#![no_std]

unsafe extern "C" {
    fn step3(a: u16, b: u16, c: u16) -> u16;
}

#[unsafe(no_mangle)]
pub extern "C" fn bench_run(seed: u16) -> u16 {
    let mut state = seed;
    for i in 0u16..128 {
        // The runner compiles step3 as a separate Rust object with this ABI.
        state = unsafe { step3(state, i + 1, seed ^ (i * 257)) };
    }
    state
}
