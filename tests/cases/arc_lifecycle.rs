use coco_runtime::{sync::Arc,atomic::{AtomicU16,Ordering::*}};
#[cfg(target_arch="mc6809")]#[global_allocator]static HEAP:coco_runtime::arena::GlobalArena<512,32>=unsafe{coco_runtime::arena::GlobalArena::new()};
static DROPS:AtomicU16=AtomicU16::new(0);
struct Probe(u16);impl Drop for Probe{fn drop(&mut self){DROPS.fetch_add(1,SeqCst);}}
#[inline(never)]fn make(v:u16)->Arc<Probe>{Arc::new(Probe(v))}
pub fn run(a:u16,b:u16,_:u16)->u32{
 DROPS.store(0,SeqCst);
 for round in 0..64{
  let p=make(a.wrapping_add(round)^b);let weak=Arc::downgrade(&p);let q=p.clone();
  if Arc::strong_count(&p)!=2||Arc::weak_count(&p)!=1||q.0!=a.wrapping_add(round)^b{return 2;}
  drop(p);let Some(r)=weak.upgrade()else{return 3;};if Arc::strong_count(&q)!=2{return 4;}drop(r);drop(q);
  if weak.upgrade().is_some()||DROPS.load(Acquire)!=round+1{return 5;}drop(weak);
 }
 #[cfg(target_arch="mc6809")]if unsafe{HEAP.used_bytes()}!=0{return 6;}
 let mut unique=Arc::new(a);if let Some(p)=Arc::get_mut(&mut unique){*p=b;}else{return 7;}
 match Arc::try_unwrap(unique){Ok(v)if v==b=>1,_=>8}
}
