fn inc(x:u16)->u16 {x.wrapping_add(1)}
fn dec(x:u16)->u16 {x.wrapping_sub(1)}
#[inline(never)] fn invoke(f:fn(u16)->u16,x:u16)->u16 {f(x)}
pub fn run(a:u16,b:u16,_:u16)->u32 {invoke(if b==0 {inc}else{dec},a) as u32}
