use coco_runtime::atomic::{AtomicU64,AtomicI64,Ordering::*};
pub fn run(a:u16,b:u16,c:u16)->u32{
 let initial=0x12345678ffff0000u64|a as u64;let x=AtomicU64::new(initial);
 if x.fetch_add(b as u64,AcqRel)!=initial{return 2;}
 let next=initial.wrapping_add(b as u64);if x.compare_exchange(next,!next,SeqCst,Acquire)!=Ok(next){return 3;}
 if x.load(Relaxed)!=!next{return 4;}
 let signed=AtomicI64::new(i64::MIN);if signed.fetch_sub(1,SeqCst)!=i64::MIN||signed.load(Acquire)!=i64::MAX{return 5;}
 x.fetch_xor((c as u64)<<32,SeqCst);let value=x.load(Relaxed);(value>>32)as u32^value as u32
}
