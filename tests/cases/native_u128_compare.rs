pub fn run(a:u16,b:u16,c:u16)->u32 {
 let mut ab=[0x5au8;16];ab[0]=(a>>8) as u8;ab[1]=a as u8;ab[14]=(b>>8) as u8;ab[15]=b as u8;
 let mut bb=[0xa5u8;16];bb[0]=(b>>8) as u8;bb[1]=b as u8;bb[14]=(a>>8) as u8;bb[15]=a as u8;
 if c&1==0{bb=ab;}
 if c&2!=0{bb=ab;bb[8]^=0xff;}
 let x=u128::from_be_bytes(ab);let y=u128::from_be_bytes(bb);
 let (_,carry)=x.overflowing_add(y);let (_,borrow)=x.overflowing_sub(y);
 (x<y) as u32|(((x>y) as u32)<<1)|(((x==y) as u32)<<2)|((((x as i128)<(y as i128)) as u32)<<3)|((((x as i128)>(y as i128)) as u32)<<4)|((carry as u32)<<5)|((borrow as u32)<<6)
}
