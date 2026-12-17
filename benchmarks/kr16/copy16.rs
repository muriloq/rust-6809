#![no_std]

use core::mem::MaybeUninit;

#[unsafe(no_mangle)]
pub extern "C" fn bench_run(mut state: u16) -> u16 {
    let mut source = MaybeUninit::<[u16; 64]>::uninit();
    let mut destination = MaybeUninit::<[u16; 64]>::uninit();
    let src = source.as_mut_ptr().cast::<u16>();
    let dst = destination.as_mut_ptr().cast::<u16>();

    // Both arrays stay on the stack. Initialize each word before reading it.
    unsafe {
        for i in 0..64 {
            state = state.wrapping_mul(109).wrapping_add(89);
            src.add(i).write(state);
        }
        for i in 0..64 {
            dst.add(i).write(src.add(i).read());
        }
        // Each word moves one slot down. Visit low addresses first
        // so every source word is read before overwrite.
        for i in 0..63 {
            dst.add(i).write(dst.add(i + 1).read());
        }

        let mut checksum = 0u16;
        for i in 0..64 {
            checksum = checksum.wrapping_add(dst.add(i).read() ^ (i as u16 * 257));
        }
        checksum
    }
}
