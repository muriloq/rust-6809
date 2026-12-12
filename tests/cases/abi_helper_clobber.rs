// Each volatile load must survive an opaque native call that overwrites its source.
unsafe extern "C" { fn stress_clobber(p: *mut u8, n: u16, selector: u16) -> u16; fn stress_identity(x: u16) -> u16; }
pub fn run(a: u16, b: u16, c: u16) -> u32 {
    let mut seed = [0u32; 16];
    let base = ((a as u32) << 16) | b as u32;
    for i in 0..16 { seed[i] = base.wrapping_add((i as u32).wrapping_mul(0x01010101)).rotate_left(i as u32); }
    unsafe {
        let v0 = core::ptr::read_volatile(seed.as_ptr().add(0)) as u8;
        let v1 = core::ptr::read_volatile(seed.as_ptr().add(1)) as u16;
        let v2 = core::ptr::read_volatile(seed.as_ptr().add(2)) as u32;
        let v3 = core::ptr::read_volatile(seed.as_ptr().add(3)) as u8;
        let v4 = core::ptr::read_volatile(seed.as_ptr().add(4)) as u16;
        let v5 = core::ptr::read_volatile(seed.as_ptr().add(5)) as u32;
        let v6 = core::ptr::read_volatile(seed.as_ptr().add(6)) as u8;
        let v7 = core::ptr::read_volatile(seed.as_ptr().add(7)) as u16;
        let v8 = core::ptr::read_volatile(seed.as_ptr().add(8)) as u32;
        let v9 = core::ptr::read_volatile(seed.as_ptr().add(9)) as u8;
        let v10 = core::ptr::read_volatile(seed.as_ptr().add(10)) as u16;
        let v11 = core::ptr::read_volatile(seed.as_ptr().add(11)) as u32;
        let v12 = core::ptr::read_volatile(seed.as_ptr().add(12)) as u8;
        let v13 = core::ptr::read_volatile(seed.as_ptr().add(13)) as u16;
        let v14 = core::ptr::read_volatile(seed.as_ptr().add(14)) as u32;
        let v15 = core::ptr::read_volatile(seed.as_ptr().add(15)) as u8;
        let selector = stress_clobber(seed.as_mut_ptr().cast(), 64, c);
        let x = 0xffff0000u32 | stress_identity(a) as u32;
        let y = 0x01010000u32 | b as u32;
        let product = x.wrapping_mul(y);
        let divisor = (b as u32) | 1;
        let q = product / divisor;
        let r = product % divisor;
        let selector = selector ^ q as u16 ^ r as u16;
        let saved = match selector & 15 {
            0 => v0 as u32,
            1 => v1 as u32,
            2 => v2 as u32,
            3 => v3 as u32,
            4 => v4 as u32,
            5 => v5 as u32,
            6 => v6 as u32,
            7 => v7 as u32,
            8 => v8 as u32,
            9 => v9 as u32,
            10 => v10 as u32,
            11 => v11 as u32,
            12 => v12 as u32,
            13 => v13 as u32,
            14 => v14 as u32,
            _ => v15 as u32,
        };
        saved.wrapping_add(q.rotate_left(7)) ^ r
    }
}
