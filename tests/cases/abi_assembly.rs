unsafe extern "C" {
    fn asm_mix(a: u16, b: u16, c: u8) -> u16;
    fn asm_preserve(a: u16, b: u16) -> u16;
}

#[inline(never)]
fn inner(a: u16, b: u16) -> u16 {
    a.wrapping_add(b)
}

#[unsafe(no_mangle)]
pub extern "C" fn rust_callee(a: u16, b: u16) -> u16 {
    inner(a, b)
}

pub fn run(a: u16, b: u16, c: u16) -> u32 {
    let sum = unsafe { asm_mix(a, b, c as u8) };
    let preserved = unsafe { asm_preserve(a, b) };
    ((preserved as u32) << 16) | sum as u32
}
