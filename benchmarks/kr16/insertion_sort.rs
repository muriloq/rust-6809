#![no_std]

#[unsafe(no_mangle)]
pub extern "C" fn bench_run(mut state: u16) -> u16 {
    let mut data = [0u16; 64];
    for value in &mut data {
        state = state.wrapping_mul(109).wrapping_add(89);
        *value = state >> 8;
    }

    for i in 1..data.len() {
        let value = data[i];
        let mut j = i;
        while j > 0 && data[j - 1] > value {
            data[j] = data[j - 1];
            j -= 1;
        }
        data[j] = value;
    }

    let mut checksum = 0u16;
    for &value in &data {
        checksum = checksum.wrapping_mul(3).wrapping_add(value);
    }
    checksum
}
