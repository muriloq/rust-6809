#[inline(never)]fn original(a:u16,b:u16)->i64 {((a as i16 as i64)<<48)|((b as i64)<<16)|0x8001}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let value=original(a,b) as i128;let bytes=value.to_be_bytes();let i=(c&3) as usize*4;
 u32::from_be_bytes([bytes[i],bytes[i+1],bytes[i+2],bytes[i+3]])
}
