pub fn run(a:u16,b:u16,_:u16)->u32 { ((a as i16) >> (b&15)) as i32 as u32 }
