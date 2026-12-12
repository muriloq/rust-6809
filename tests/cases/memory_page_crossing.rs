unsafe extern "C" {
    fn stress_observe(p: *mut u8);
    fn stress_page_check(p: *const u8, length: u16) -> u16;
}
#[repr(C)]
struct Source { before: [u8; 8], bytes: [u8; 544], after: [u8; 8] }
#[repr(C)]
struct Destination { before: [u8; 8], bytes: [u8; 64], after: [u8; 8] }
// Include the buffer page number: a pattern repeating every 256 bytes could
// hide a copy helper that loses carry when advancing its source pointer.
fn pattern(a: u16, b: u16, i: usize) -> u8 {
    (a as u8).wrapping_add((i as u8).wrapping_mul(37)) ^ b as u8
        ^ ((i >> 8) as u8).wrapping_mul(0x5b)
}
pub fn run(a: u16, b: u16, c: u16) -> u32 {
    let n = 17 + (c & 31) as usize;
    let mut src = Source { before: [0xa5; 8], bytes: [0; 544], after: [0x5a; 8] };
    let mut dst = Destination { before: [0xa5; 8], bytes: [0xcc; 64], after: [0x5a; 8] };
    for i in 0..544 { src.bytes[i] = pattern(a, b, i); }
    let advance = (256usize.wrapping_sub(src.bytes.as_ptr() as usize & 255)) & 255;
    let start = advance + 240;
    unsafe {
        let p = src.bytes.as_ptr().add(start);
        if stress_page_check(p, n as u16) != 1 { return 0xfffe; }
        core::ptr::copy_nonoverlapping(p, dst.bytes.as_mut_ptr(), n);
        stress_observe(dst.bytes.as_mut_ptr());
    }
    if src.before != [0xa5; 8] || src.after != [0x5a; 8] || dst.before != [0xa5; 8] || dst.after != [0x5a; 8] { return 0xffff; }
    for i in 0..64 {
        let expected = if i < n { pattern(a, b, start + i) } else { 0xcc };
        if dst.bytes[i] != expected { return (i + 1) as u32; }
    }
    for i in 0..544 {
        if src.bytes[i] != pattern(a, b, i) { return 0x1000 + i as u32; }
    }
    0
}
