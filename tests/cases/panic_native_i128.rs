pub fn run(a:u16,b:u16,c:u16)->u32 {
 let numerator=i128::MIN.wrapping_add(a as i128);let denominator=b as i16 as i128;
 let bytes=(numerator/denominator).to_be_bytes();let i=(c&3) as usize*4;
 u32::from_be_bytes([bytes[i],bytes[i+1],bytes[i+2],bytes[i+3]])
}
