#[inline(never)]fn calculate(x:u128,c:u16)->u128 {
 match c&40 {0=>x/10,8=>x%10,32=>((x as i128)/10) as u128,_=>((x as i128)%10) as u128}
}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let mut bytes=if c&64!=0 {[0u8;16]}else{[255u8;16]};
 bytes[0]=(a>>8) as u8;bytes[1]=a as u8;bytes[14]=(b>>8) as u8;bytes[15]=b as u8;
 let result=calculate(u128::from_be_bytes(bytes),c).to_be_bytes();let i=(c&3) as usize*4;
 u32::from_be_bytes([result[i],result[i+1],result[i+2],result[i+3]])
}
