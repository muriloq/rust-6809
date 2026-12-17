extern crate alloc;
use alloc::{vec::Vec,string::String,collections::VecDeque};
#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
 let mut digest=0u32;
 for round in 0..(256+(c&3)*32){
  let mut v=Vec::new();if v.try_reserve_exact(4).is_err(){return 0xbad56001;}
  for i in 0..4u16{v.push(a.wrapping_add(round).wrapping_add(i)^b);}
  if v.try_reserve_exact(8).is_err(){return 0xbad56002;}
  let mut text=String::new();if text.try_reserve_exact(8).is_err(){return 0xbad56003;}
  let mut queue=VecDeque::new();if queue.try_reserve_exact(8).is_err(){return 0xbad56004;}
  for i in 0..4{let expected=a.wrapping_add(round).wrapping_add(i as u16)^b;if v[i]!=expected{return 0xbad56005;}
   let byte=65+(expected&15)as u8;text.push(byte as char);queue.push_front(expected.wrapping_add(c));}
  for i in 0..4{let value=queue.pop_back().unwrap();let expected=(a.wrapping_add(round).wrapping_add(i as u16)^b).wrapping_add(c);
   if value!=expected||text.as_bytes()[i]!=65+((a.wrapping_add(round).wrapping_add(i as u16)^b)&15)as u8{return 0xbad56006;}
   digest=digest.wrapping_mul(33).wrapping_add(value as u32^text.as_bytes()[i]as u32);
  }
 }
 if api_verifier::stats()[3]<1024{return 0xbad56007;}digest
}
pub fn run(a:u16,b:u16,c:u16)->u32{if !api_verifier::begin(){return 0xbad56f01;}let result=exercise(a,b,c);if !api_verifier::end(){return 0xbad56f02;}result}
