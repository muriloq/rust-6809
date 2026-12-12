#[inline(never)]
fn overflow(a: u16, b: u16, c: u16) -> bool {
    let carry = a.overflowing_add(b).1;
    if c & 1 == 0 { carry } else { (a as u8).overflowing_add(b as u8).1 }
}

pub fn run(a: u16, b: u16, c: u16) -> u32 { overflow(a, b, c) as u32 }
