#![no_std]

#[unsafe(no_mangle)]
pub extern "C" fn bench_run(seed: u16) -> u16 {
    let base = seed & 255;
    let mut data = [0u16; 64];
    for (i, value) in data.iter_mut().enumerate() {
        *value = base + i as u16 * 257;
    }

    let mut checksum = 0u16;
    for i in 0u16..96 {
        let key = base + (((seed & 63) + i * 13) & 63) * 257 + (i & 1);
        let (mut low, mut high) = (0i16, 63i16);
        let mut found = 0;
        while low <= high {
            let mid = (low + high) / 2;
            let value = data[mid as usize];
            if value == key {
                found = mid as u16 + 1;
                break;
            }
            if value < key {
                low = mid + 1;
            } else {
                high = mid - 1;
            }
        }
        checksum = checksum.wrapping_mul(3).wrapping_add(found);
    }
    checksum
}
