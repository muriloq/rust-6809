struct Pair {a:u16,b:u16}
#[inline(never)] fn pair(a:u16,b:u16)->Pair {Pair{a:a.wrapping_add(1),b:b.wrapping_sub(1)}}
pub fn run(a:u16,b:u16,_:u16)->u32 {let p=pair(a,b);((p.a as u32)<<16)|p.b as u32}
