#![no_std]
#![crate_type = "lib"]

mod case;

#[unsafe(no_mangle)]
pub extern "C" fn rust_entry(a: u16, b: u16, c: u16) -> u32 {
    case::run(a, b, c)
}

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    unsafe {
        core::ptr::write_volatile(0x3e00 as *mut u16, 0xdead);
    }
    rust_panic()
}

#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn rust_panic() -> ! {
    loop { core::hint::spin_loop(); }
}
