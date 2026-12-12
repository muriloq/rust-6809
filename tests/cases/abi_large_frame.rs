unsafe extern "C" { fn stress_frame_bridge(p: *mut u8, selector: u16) -> u16; }
#[repr(C)]
struct Frame { before: [u8; 8], bytes: [u8; 192], after: [u8; 8] }
// Two independent opaque pointer arguments force both positive and negative offsets.
#[unsafe(no_mangle)]
#[inline(never)]
pub unsafe extern "C" fn stress_frame_read(base: *const u8, center: *const u8, s: u16) -> u16 {
    unsafe { match s % 12 {
        0 => core::ptr::read_volatile(base.add(0)) as u16,
        1 => core::ptr::read_volatile(base.add(15)) as u16,
        2 => core::ptr::read_volatile(base.add(16)) as u16,
        3 => core::ptr::read_volatile(base.add(127)) as u16,
        4 => core::ptr::read_volatile(base.add(128)) as u16,
        5 => core::ptr::read_volatile(base.add(191)) as u16,
        6 => core::ptr::read_volatile(center.offset(-129)) as u16,
        7 => core::ptr::read_volatile(center.offset(-128)) as u16,
        8 => core::ptr::read_volatile(center.offset(-17)) as u16,
        9 => core::ptr::read_volatile(center.offset(-16)) as u16,
        10 => core::ptr::read_volatile(center.offset(-1)) as u16,
        _ => core::ptr::read_volatile(center.offset(0)) as u16,
    } }
}
pub fn run(a: u16, _: u16, c: u16) -> u32 {
    let mut frame = Frame { before: [0xa5; 8], bytes: [0; 192], after: [0x5a; 8] };
    for i in 0..192 { frame.bytes[i] = (a as u8).wrapping_add((i as u8).wrapping_mul(37)); }
    let value = unsafe { stress_frame_bridge(frame.bytes.as_mut_ptr(), c) };
    if frame.before != [0xa5; 8] || frame.after != [0x5a; 8] { return 0xffff; }
    value as u32
}
