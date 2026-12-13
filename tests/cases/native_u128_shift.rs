#[inline(never)]fn shifted(a:u128,n:u32,op:u16)->u128 {match op&3 {0=>a.wrapping_shl(n),1=>a.wrapping_shr(n),2=>((a as i128).wrapping_shr(n)) as u128,_=>a.rotate_left(n)}}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let mut bytes=[255u8;16];bytes[0]=(a>>8) as u8;bytes[1]=a as u8;bytes[14]=(b>>8) as u8;bytes[15]=b as u8;
 let result=shifted(u128::from_be_bytes(bytes),((c>>4)&127) as u32,c).to_be_bytes();let i=((c>>2)&3) as usize*4;
 u32::from_be_bytes([result[i],result[i+1],result[i+2],result[i+3]])
}
