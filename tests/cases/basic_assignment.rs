pub fn run(a:u16,b:u16,_:u16)->u32 { let mut x=a; x=x.wrapping_add(b); x as u32 }
