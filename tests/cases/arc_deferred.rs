use coco_runtime::{sync::{Arc,DeferredDrops},atomic::{AtomicU16,Ordering::*}};
#[cfg(target_arch="mc6809")]#[global_allocator]static HEAP:coco_runtime::arena::GlobalArena<512,32>=unsafe{coco_runtime::arena::GlobalArena::new()};
static QUEUE:DeferredDrops<2>=DeferredDrops::new();static DROPS:AtomicU16=AtomicU16::new(0);
struct Probe(u16);impl Drop for Probe{fn drop(&mut self){DROPS.fetch_add(1,SeqCst);}}
pub fn run(a:u16,b:u16,_:u16)->u32{
 DROPS.store(0,SeqCst);
 for round in 0..32{
  let arc=Arc::new(Probe(a^b^round));let weak=Arc::downgrade(&arc);
  let Ok(p)=QUEUE.try_wrap(arc)else{return 2;};let Some(q)=p.try_clone()else{return 3;};
  if p.try_clone().is_some()||QUEUE.available()!=0||q.0!=a^b^round{return 4;}
  drop(p);drop(q);if DROPS.load(Acquire)!=round||weak.upgrade().is_none(){return 5;}
  if unsafe{QUEUE.drain(0)}!=0||unsafe{QUEUE.drain(1)}!=1||DROPS.load(Acquire)!=round{return 6;}
  if unsafe{QUEUE.drain(1)}!=1||DROPS.load(Acquire)!=round+1||weak.upgrade().is_some()||QUEUE.available()!=2{return 7;}drop(weak);
 }
 #[cfg(target_arch="mc6809")]if unsafe{HEAP.used_bytes()}!=0{return 8;}1
}
