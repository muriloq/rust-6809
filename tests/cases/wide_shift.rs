pub fn run(a:u16,b:u16,c:u16)->u32 {let x=((a as u32)<<16)|b as u32;x.wrapping_shl((c%32) as u32)}
