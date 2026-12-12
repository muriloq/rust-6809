#[inline(never)]
fn overflow(a: u16, b: u16) -> bool { a.overflowing_add(b).1 }

pub fn run(a: u16, b: u16, _: u16) -> u32 { overflow(a, b) as u32 }
