unsafe extern "C" { fn stress_observe(p: *mut u8); }
#[repr(C)]
struct Arena { before: [u8; 8], bytes: [u8; 260], after: [u8; 8] }
fn pattern(i: usize) -> u8 { (i as u8).wrapping_mul(37).wrapping_add(11) }
pub fn run(a: u16, b: u16, c: u16) -> u32 {
    let n = (a % 130) as usize;
    let src = (b & 1) as usize;
    let dst = (c & 1) as usize;
    let mut arena = Arena { before: [0xa5; 8], bytes: [0; 260], after: [0x5a; 8] };
    for i in 0..260 { arena.bytes[i] = pattern(i); }
    unsafe {
        let p = arena.bytes.as_mut_ptr();
        core::ptr::copy(p.add(src), p.add(dst), n);
        stress_observe(p);
    }
    if arena.before != [0xa5; 8] || arena.after != [0x5a; 8] { return 0xffff; }
    for i in 0..260 {
        let original = if i >= dst && i < dst + n { src + i - dst } else { i };
        if arena.bytes[i] != pattern(original) { return (i + 1) as u32; }
    }
    0
}
