extern crate alloc;
use alloc::vec::Vec;
#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
 let mut v=Vec::new();if v.try_reserve_exact(8).is_err(){return 0xbad51001;}
 for i in 0..8u16{v.push(a.wrapping_add(i)^b);}
 let ptr=v.as_ptr();let cap=v.capacity();api_verifier::fail_next();
 if v.try_reserve_exact(cap+16).is_ok(){return 0xbad51002;}
 if v.len()!=8||v.capacity()!=cap||v.as_ptr()!=ptr||api_verifier::failures()!=1{return 0xbad51003;}
 let mut digest=0u32;
 for i in 0..8{if v[i]!=a.wrapping_add(i as u16)^b{return 0xbad51004;}digest=digest.wrapping_mul(33).wrapping_add(v[i]as u32);}
 if v.try_reserve_exact(16).is_err(){return 0xbad51005;}v.push(c);
 digest.wrapping_mul(33).wrapping_add(*v.last().unwrap()as u32)
}
pub fn run(a:u16,b:u16,c:u16)->u32{if !api_verifier::begin(){return 0xbad51f01;}let result=exercise(a,b,c);if !api_verifier::end(){return 0xbad51f02;}result}
