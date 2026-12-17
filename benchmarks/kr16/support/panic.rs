#![no_std]

use core::panic::PanicInfo;

unsafe extern "C" {
    fn _rpterr() -> !;
}

#[panic_handler]
fn panic(_: &PanicInfo<'_>) -> ! {
    // The upstream harness stops USIM with a nonzero exit status.
    unsafe { _rpterr() }
}

// Picolibc can reach _exit through abort. The harness treats every such
// termination as a failed benchmark, regardless of the supplied status.
#[unsafe(no_mangle)]
extern "C" fn _exit(_: i16) -> ! {
    unsafe { _rpterr() }
}
