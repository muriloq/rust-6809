#![no_std]
#![crate_type = "lib"]

mod case;

#[unsafe(no_mangle)]
pub extern "C" fn rust_entry(a: u16, b: u16, c: u16) -> u32 {
    case::run(a, b, c)
}

unsafe extern "C" { fn os9_abort() -> !; }

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    unsafe { os9_abort() }
}
