#[inline(never)] fn f(x:u16)->u16 { x.wrapping_add(3) }
pub fn run(a:u16,_:u16,_:u16)->u32 { f(a) as u32 }
