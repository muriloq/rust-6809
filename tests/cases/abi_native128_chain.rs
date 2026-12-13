#[inline(never)]fn compute(x:u128,y:u128,n:u32)->u128 {
 let product=x.wrapping_mul(y);
 let quotient=product.wrapping_add(x)/y;
 (quotient^product).wrapping_add(y.rotate_left(n))
}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let mut ab=[255u8;16];ab[0]=(a>>8) as u8;ab[1]=a as u8;ab[14]=(b>>8) as u8;ab[15]=b as u8;
 let mut bb=[0u8;16];bb[0]=(b>>8) as u8;bb[1]=b as u8;bb[14]=(a>>8) as u8;bb[15]=a as u8|1;
 let result=compute(u128::from_be_bytes(ab),u128::from_be_bytes(bb),((c>>2)&127) as u32).to_be_bytes();
 let i=(c&3) as usize*4;u32::from_be_bytes([result[i],result[i+1],result[i+2],result[i+3]])
}
