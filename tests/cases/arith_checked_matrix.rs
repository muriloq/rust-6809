pub fn run(a:u16,b:u16,c:u16)->u32 {
 match c%12 {
  0=>{let(v,f)=a.overflowing_add(b);v as u32|((f as u32)<<16)},
  1=>{let(v,f)=a.overflowing_sub(b);v as u32|((f as u32)<<16)},
  2=>{let(v,f)=a.overflowing_mul(b);v as u32|((f as u32)<<16)},
  3=>a.saturating_add(b) as u32,4=>a.saturating_sub(b) as u32,5=>a.saturating_mul(b) as u32,
  6=>match a.checked_add(b){Some(v)=>v as u32,None=>0x10000},
  7=>match a.checked_sub(b){Some(v)=>v as u32,None=>0x10000},
  8=>match a.checked_mul(b){Some(v)=>v as u32,None=>0x10000},
  9=>(a as i16).saturating_add(b as i16) as u16 as u32,
  10=>(a as i16).saturating_sub(b as i16) as u16 as u32,
  _=>(a as i16).saturating_mul(b as i16) as u16 as u32,
 }
}
