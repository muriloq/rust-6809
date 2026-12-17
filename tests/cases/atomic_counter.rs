use coco_runtime::atomic::{AtomicU16,AtomicU32,Ordering::*};
pub fn run(a:u16,b:u16,c:u16)->u32{
 let x=AtomicU16::new(a);let y=AtomicU32::new(((a as u32)<<16)|b as u32);
 if x.fetch_add(b,Relaxed)!=a{return 0xbad10001;}
 let n=a.wrapping_add(b);if x.compare_exchange(n,c,AcqRel,Acquire)!=Ok(n){return 0xbad10002;}
 if x.compare_exchange(!c,0,SeqCst,SeqCst)!=Err(c){return 0xbad10003;}
 if x.swap(n,Release)!=c{return 0xbad10004;}
 y.fetch_add(c as u32,SeqCst);y.fetch_xor((x.load(Acquire)as u32)<<16,SeqCst);
 y.into_inner()
}
