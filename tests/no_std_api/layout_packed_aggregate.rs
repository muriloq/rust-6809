#[repr(C,packed)]pub struct Wire{tag:u8,value:u32,tail:u16}
#[repr(C)]struct Native{tag:u8,word:u16,wide:u32}
#[repr(align(16))]struct Aligned([u16;9]);
#[unsafe(no_mangle)]#[inline(never)]pub extern "C" fn api_wire_roundtrip(mut value:Wire,seed:u16)->Wire{
 value.tag^=seed as u8;let word=unsafe{core::ptr::read_unaligned(&raw const value.value)};
 unsafe{core::ptr::write_unaligned(&raw mut value.value,word.rotate_left(7).wrapping_add(seed as u32));}
 let tail=unsafe{core::ptr::read_unaligned(&raw const value.tail)};unsafe{core::ptr::write_unaligned(&raw mut value.tail,tail.wrapping_sub(seed));}value
}
unsafe extern "C"{fn api_wire_probe(a:u16,b:u16,c:u16)->u32;}
#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
 use core::mem::{size_of,align_of,offset_of};
 if size_of::<Wire>()!=7||align_of::<Wire>()!=1||offset_of!(Wire,value)!=1||offset_of!(Wire,tail)!=5{return 0xbad49001;}
 #[cfg(target_arch="mc6809")]if size_of::<Native>()!=7||offset_of!(Native,word)!=1||offset_of!(Native,wide)!=3{return 0xbad49002;}
 #[cfg(target_arch="x86_64")]if size_of::<Native>()!=8||offset_of!(Native,word)!=2||offset_of!(Native,wide)!=4{return 0xbad49002;}
 let mut frame=Aligned([a;9]);unsafe{core::ptr::write_volatile(frame.0.as_mut_ptr().add(8),c);}
 if align_of::<Aligned>()!=16||frame.0.as_ptr()as usize%16!=0{return 0xbad49003;}
 let result=unsafe{api_wire_probe(a,b,c)};
 if unsafe{core::ptr::read_volatile(frame.0.as_ptr().add(8))}!=c{return 0xbad49004;}result
}
pub fn run(a:u16,b:u16,c:u16)->u32{exercise(a,b,c)}
// Host result adapter. The 6809 path uses the separately compiled C caller.
#[cfg(not(target_arch="mc6809"))]mod host_probe{
 #[unsafe(no_mangle)]pub extern "C" fn api_wire_probe(a:u16,b:u16,c:u16)->u32{
  let result=super::api_wire_roundtrip(super::Wire{tag:a as u8,value:((a as u32)<<16)|b as u32,tail:c},b);
  let word=unsafe{core::ptr::read_unaligned(&raw const result.value)};let tail=unsafe{core::ptr::read_unaligned(&raw const result.tail)};
  if result.tag!=(a^b)as u8||word!=(((a as u32)<<16)|b as u32).rotate_left(7).wrapping_add(b as u32)||tail!=c.wrapping_sub(b){return 0xbad49005;}
  word^((tail as u32)<<8)^result.tag as u32
 }
}
