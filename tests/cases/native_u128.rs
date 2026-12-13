fn operand(a:u16,b:u16,second:bool)->u128 {
 let mut bytes=if second {[0u8;16]} else {[255u8;16]};
 let value=if second {b}else{a};bytes[14]=(value>>8) as u8;bytes[15]=value as u8;
 if second {bytes[7]=(a>>8) as u8;bytes[8]=a as u8;}
 u128::from_be_bytes(bytes)
}
#[inline(never)]
fn calculate(a:u128,b:u128,op:u16)->u128 {
 match op&7 {0=>a.wrapping_add(b),1=>a.wrapping_sub(b),2=>a.wrapping_mul(b),3=>a/b,4=>a%b,5=>a^b,6=>a&b,_=>a|b}
}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let x=operand(a,b,false);let y=operand(a,b,true)|1;
 let result=calculate(x,y,c).to_be_bytes();let i=((c>>3)&3) as usize*4;
 u32::from_be_bytes([result[i],result[i+1],result[i+2],result[i+3]])
}
