unsafe extern "C" { fn stress_stack_probe(a: u16, b: u16, count: u16) -> u16; }
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn stress_stack_callee(a: u16, b: u16) -> u16 { a.wrapping_add(b) ^ 0x5a5a }
pub fn run(a: u16, b: u16, c: u16) -> u32 {
    unsafe { stress_stack_probe(a, b, (c & 0x7ff) + 1024) as u32 }
}
