#[inline(never)] fn f(x:u16)->u16 { x ^ 0x5a5a }
pub fn run(a:u16,b:u16,_:u16)->u32 { let x=a.wrapping_add(1); let y=f(b); ((x as u32)<<16) | y as u32 }
