#[inline(never)]fn divide(a:i128,b:i128,remainder:bool)->i128{if remainder {a%b}else{a/b}}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let mut bytes=[0u8;16];bytes[0]=(a>>8) as u8;bytes[1]=a as u8;
 if c&256==0 {bytes[12]=0x80;bytes[14]=255;bytes[15]=255;}
 let mut x=i128::from_be_bytes(bytes);
 let mut y=b as i16 as i128;
 if x==i128::MIN&&y== -1{x=x.wrapping_add(1);}
 if y==0{y=1;}
 let result=divide(x,y,c&1!=0).to_be_bytes();let i=((c>>1)&3) as usize*4;
 u32::from_be_bytes([result[i],result[i+1],result[i+2],result[i+3]])
}
