static mut DATA: u16 = 0x1234;

pub fn run(a: u16, b: u16, _: u16) -> u32 {
    unsafe {
        let pointer = &raw mut DATA;
        let initial = core::ptr::read_volatile(pointer);
        core::ptr::write_volatile(pointer, a ^ b);
        ((initial as u32) << 16) | core::ptr::read_volatile(pointer) as u32
    }
}
