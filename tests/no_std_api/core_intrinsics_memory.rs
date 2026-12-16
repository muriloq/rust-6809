#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
 use core::intrinsics::{write_bytes,copy_nonoverlapping,copy,volatile_load,volatile_store};
 let mut source=[0u16;8];let mut dest=[0xa55au16;10];dest[9]=0x5aa5;let mut model=dest;
 for i in 0..8{source[i]=a.wrapping_add(i as u16*257)^b;}
 let n=((c&15)as usize).min(8);let byte=(a^b)as u8;let pattern=(byte as u16)*257;
 unsafe{write_bytes(dest.as_mut_ptr().add(1),byte,8);}for i in 1..9{model[i]=pattern;}
 unsafe{copy_nonoverlapping(source.as_ptr(),dest.as_mut_ptr().add(1),n);}for i in 0..n{model[1+i]=source[i];}
 let length=n.min(7);
 if c&16==0{unsafe{copy(dest.as_ptr().add(1),dest.as_mut_ptr().add(2),length);}for i in(0..length).rev(){model[2+i]=model[1+i];}}
 else{unsafe{copy(dest.as_ptr().add(2),dest.as_mut_ptr().add(1),length);}for i in 0..length{model[1+i]=model[2+i];}}
 let mut witness=0u16;unsafe{volatile_store(&raw mut witness,a^b^c);}if unsafe{volatile_load(&raw const witness)}!=a^b^c{return 0xbad46001;}
 let mut digest=0u32;for i in 0..10{let value=unsafe{volatile_load(dest.as_ptr().add(i))};if value!=model[i]{return 0xbad46002;}digest=digest.wrapping_mul(33).wrapping_add(value as u32);}digest
}
pub fn run(a:u16,b:u16,c:u16)->u32{exercise(a,b,c)}
