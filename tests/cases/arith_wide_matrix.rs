pub fn run(a:u16,b:u16,c:u16)->u32 {
 let x=((a as u32)<<16)|b as u32;let y=((b as u32)<<16)|a as u32;let n=(c&31) as u32;
 match (c>>5)&7 {0=>x.wrapping_add(y),1=>x.wrapping_sub(y),2=>x.wrapping_mul(y),3=>x<<n,4=>x>>n,5=>((x as i32)>>n) as u32,6=>x/(y|1),_=>x%(y|1)}
}
