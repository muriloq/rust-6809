extern crate alloc;
use alloc::string::String;
#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
 let mut s=String::new();if s.try_reserve_exact(8).is_err(){return 0xbad52001;}
 s.push((65+(a&15))as u8 as char);s.push_str("éλ");s.push((97+(b&15))as u8 as char);
 let ptr=s.as_ptr();let cap=s.capacity();api_verifier::fail_next();
 if s.try_reserve(cap+16).is_ok(){return 0xbad52002;}
 if s.len()!=6||s.capacity()!=cap||s.as_ptr()!=ptr||api_verifier::failures()!=1{return 0xbad52003;}
 let expected=[65+(a&15)as u8,0xc3,0xa9,0xce,0xbb,97+(b&15)as u8];let mut digest=0u32;
 for i in 0..6{if s.as_bytes()[i]!=expected[i]{return 0xbad52004;}digest=digest.wrapping_mul(33).wrapping_add(s.as_bytes()[i]as u32);}
 if s.try_reserve_exact(24).is_err(){return 0xbad52005;}s.push((48+(c%10))as u8 as char);
 digest.wrapping_mul(33).wrapping_add(s.as_bytes()[6]as u32)
}
pub fn run(a:u16,b:u16,c:u16)->u32{if !api_verifier::begin(){return 0xbad52f01;}let result=exercise(a,b,c);if !api_verifier::end(){return 0xbad52f02;}result}
