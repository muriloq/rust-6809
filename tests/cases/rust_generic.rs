#[inline(never)] fn choose<T:Copy>(a:T,b:T,first:bool)->T {if first {a}else{b}}
pub fn run(a:u16,b:u16,c:u16)->u32 {choose(a,b,c==0) as u32+((choose(a as u8,b as u8,c!=0) as u32)<<16)}
