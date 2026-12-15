//! Freestanding test panic transport, compiled independently at Oz.
#![no_std]
#[cfg(target_os="os9")]unsafe extern "C"{fn os9_abort()->!;}
#[cfg(not(target_os="os9"))]unsafe extern "C"{fn rust_panic()->!;}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo<'_>)->!{
 #[cfg(target_os="os9")]unsafe{os9_abort()}
 #[cfg(not(target_os="os9"))]unsafe{core::ptr::write_volatile(0x3e00 as *mut u16,0xdead);rust_panic()}
}
