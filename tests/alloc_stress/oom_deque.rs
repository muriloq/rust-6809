extern crate alloc;
use alloc::collections::VecDeque;
#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
 let mut q=VecDeque::new();if q.try_reserve_exact(8).is_err(){return 0xbad53001;}
 for i in 0..8u16{q.push_back(a.wrapping_add(i)^b);}for _ in 0..3{q.pop_front();}
 for i in 0..3u16{q.push_back(c.wrapping_add(i));}
 let cap=q.capacity();let (f,s)=q.as_slices();if s.is_empty(){return 0xbad53002;}let pointers=(f.as_ptr(),s.as_ptr());let lengths=(f.len(),s.len());
 api_verifier::fail_next();if q.try_reserve(cap+16).is_ok(){return 0xbad53003;}
 let(f,s)=q.as_slices();if q.len()!=8||q.capacity()!=cap||(f.as_ptr(),s.as_ptr())!=pointers||(f.len(),s.len())!=lengths||api_verifier::failures()!=1{return 0xbad53004;}
 let mut digest=0u32;for i in 0..8{let expected=if i<5{a.wrapping_add(i as u16+3)^b}else{c.wrapping_add(i as u16-5)};
 if q[i]!=expected{return 0xbad53005;}digest=digest.wrapping_mul(33).wrapping_add(q[i]as u32);}
 if q.try_reserve_exact(16).is_err(){return 0xbad53006;}q.push_front(b);q.push_back(a);
 digest^((q.pop_front().unwrap()as u32)<<16)^q.pop_back().unwrap()as u32
}
pub fn run(a:u16,b:u16,c:u16)->u32{if !api_verifier::begin(){return 0xbad53f01;}let result=exercise(a,b,c);if !api_verifier::end(){return 0xbad53f02;}result}
