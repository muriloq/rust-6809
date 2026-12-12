pub fn run(a:u16,b:u16,_:u16)->u32 {if b==0 {return 0xffff_ffff;} let x=a as u32;let y=b as u32;((x/y)<<16)|(x%y)}
