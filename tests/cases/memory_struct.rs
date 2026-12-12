struct Pair {a:u16,b:u16}
pub fn run(a:u16,b:u16,c:u16)->u32 {let mut p=Pair{a,b};p.b=p.b.wrapping_add(c);((p.a as u32)<<16)|p.b as u32}
