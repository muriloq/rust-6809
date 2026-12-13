#![no_std]

// Cartridge text memory; no BASIC services are used.
#[unsafe(no_mangle)]
pub extern "C" fn coco_main() -> u16 {
    #[cfg(not(target_os="os9"))]
    for (i, byte) in b"RUST ON THE COCO".iter().enumerate() {
        unsafe {core::ptr::write_volatile((0x0400+i) as *mut u8,byte&0x3f);}
    }
    // Explicit result for the emulator smoke check.
    42
}

#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->! {loop {core::hint::spin_loop();}}
