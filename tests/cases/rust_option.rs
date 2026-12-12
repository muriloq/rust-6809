#[inline(never)] fn maybe(a:u16)->Option<u16> {if a==0 {None}else{Some(a)}}
pub fn run(a:u16,b:u16,_:u16)->u32 {maybe(a).unwrap_or(b) as u32}
