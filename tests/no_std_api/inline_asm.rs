#[inline(never)]
pub fn exercise(a: u16, b: u16, c: u16) -> u32 {
    let sum = a.wrapping_add(b);
    let mut value = sum.rotate_left((c & 15) as u32) ^ b;
    // Exercise a generic register operand and return its output. The templates
    // are architecture-specific, while input vectors and Rust logic are shared.
    #[cfg(target_arch = "mc6809")]
    unsafe { core::arch::asm!("tfr {0}, {0}", inout(reg) value); }
    #[cfg(target_arch = "x86_64")]
    unsafe { core::arch::asm!("xchg {0:x}, {0:x}", inout(reg) value); }
    #[cfg(not(any(target_arch = "mc6809", target_arch = "x86_64")))]
    unsafe { core::arch::asm!("nop"); }
    ((value as u32) << 16) | (a ^ c) as u32
}

pub fn run(a: u16, b: u16, c: u16) -> u32 {
    exercise(a, b, c)
}
