// Host adapter for the target-only assembly probes. Rust test body is shared.
#[unsafe(no_mangle)]
pub extern "C" fn asm_mix(a: u16, b: u16, c: u8) -> u16 {
    a.wrapping_add(b).wrapping_add(c as u16)
}
#[unsafe(no_mangle)]
pub extern "C" fn asm_preserve(a: u16, b: u16) -> u16 {
    unsafe extern "C" { fn rust_callee(a: u16, b: u16) -> u16; }
    unsafe { rust_callee(a, b) }
}
