#[inline(never)] fn value(a:u16,b:u16)->Result<u16,u16> {if a<b {Ok(a)}else{Err(b)}}
pub fn run(a:u16,b:u16,_:u16)->u32 {match value(a,b) {Ok(x)=>x as u32,Err(x)=>0x10000|x as u32}}
