#[inline(never)] fn change(x:&mut u16,v:u16) {*x=x.wrapping_add(v);}
pub fn run(a:u16,b:u16,_:u16)->u32 {let mut x=a; change(&mut x,b);x as u32}
