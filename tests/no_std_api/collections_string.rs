extern crate alloc;
use alloc::string::String;
#[cfg(target_arch="mc6809")]
#[global_allocator]static HEAP:coco_runtime::arena::GlobalArena<512,32>=unsafe{coco_runtime::arena::GlobalArena::new()};
#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
 let mut digest=0u32;
 for round in 0..(1+(c&3)){
  let first=b'A'+((a.wrapping_add(round))&15)as u8;
  let last=b'a'+((b^round)&15)as u8;
  let mut text=String::new();if text.try_reserve_exact(8).is_err(){return 0xbad41001;}
  text.push(first as char);text.push_str("é");text.push(last as char);
  if !text.is_char_boundary(1)||text.is_char_boundary(2){return 0xbad41002;}
  text.insert_str(1,"xy");text.replace_range(1..3,"λ");
  if text.remove(0)!=first as char||text.pop()!=Some(last as char){return 0xbad41003;}
  text.push(first as char);text.push(last as char);
  let bytes=text.clone().into_bytes();let text=match String::from_utf8(bytes){Ok(s)=>s,Err(_)=>return 0xbad41004};
  let expected=[0xce,0xbb,0xc3,0xa9,first,last];
  if text.len()!=expected.len(){return 0xbad41005;}
  for i in 0..expected.len(){if text.as_bytes()[i]!=expected[i]{return 0xbad41006;}digest=digest.wrapping_mul(33).wrapping_add(text.as_bytes()[i]as u32);}
 }
 digest
}
pub fn run(a:u16,b:u16,c:u16)->u32{let value=exercise(a,b,c);
 #[cfg(target_arch="mc6809")]if unsafe{HEAP.used_bytes()}!=0{return 0xbad41007;}
 value
}
