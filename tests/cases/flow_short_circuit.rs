pub fn run(a:u16,b:u16,_:u16)->u32 { let mut hits=0u32; let yes=a!=0 && {hits=1;b!=0}; hits*2+yes as u32 }
