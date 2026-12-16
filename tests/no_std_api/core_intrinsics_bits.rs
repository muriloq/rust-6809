#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
 use core::intrinsics::{add_with_overflow,sub_with_overflow,mul_with_overflow,bitreverse,ctlz,cttz,bswap};
 let add=add_with_overflow(a,b);let sub=sub_with_overflow(a,b);let mul=mul_with_overflow(a,b);
 let wide_add=a as u32+b as u32;let wide_mul=a as u32*b as u32;
 if add!=(wide_add as u16,wide_add>65535)||sub!=(a.wrapping_sub(b),a<b)||mul!=(wide_mul as u16,wide_mul>65535){return 0xbad45001;}
 let reverse=bitreverse(a);let swap=bswap(b);let leading=ctlz(a);let trailing=cttz(b);
 let mut expected_reverse=0u16;for i in 0..16{expected_reverse=(expected_reverse<<1)|((a>>i)&1);}
 let mut expected_leading=0;while expected_leading<16&&(a&(0x8000>>expected_leading))==0{expected_leading+=1;}
 let mut expected_trailing=0;while expected_trailing<16&&(b&(1<<expected_trailing))==0{expected_trailing+=1;}
 if reverse!=expected_reverse||swap!=((b>>8)|(b<<8))||leading!=expected_leading||trailing!=expected_trailing{return 0xbad45002;}
 let values=[add.0,add.1 as u16,sub.0,sub.1 as u16,mul.0,mul.1 as u16,reverse,swap,leading as u16,trailing as u16,a.rotate_left((c&15)as u32)];
 let mut digest=0u32;for value in values{digest=digest.wrapping_mul(33).wrapping_add(value as u32);}digest
}
pub fn run(a:u16,b:u16,c:u16)->u32{exercise(a,b,c)}
