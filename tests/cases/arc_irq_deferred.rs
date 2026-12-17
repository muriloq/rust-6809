use coco_runtime::{sync::{Arc,DeferredArc,DeferredDrops},atomic::{AtomicU16,Ordering::*}};
#[cfg(target_arch="mc6809")]#[global_allocator]static HEAP:coco_runtime::arena::GlobalArena<512,32>=unsafe{coco_runtime::arena::GlobalArena::new()};
static QUEUE:DeferredDrops<2>=DeferredDrops::new();static DROPS:AtomicU16=AtomicU16::new(0);static TICKS:AtomicU16=AtomicU16::new(0);
struct Probe(u16);impl Drop for Probe{fn drop(&mut self){DROPS.fetch_add(1,SeqCst);}}
#[cfg(target_arch="mc6809")]static SLOT:coco_runtime::critical::Mutex<core::cell::RefCell<Option<DeferredArc<Probe,2>>>>=coco_runtime::critical::Mutex::new(core::cell::RefCell::new(None));
#[cfg(target_arch="mc6809")]unsafe extern "C" fn tick(){let p=coco_runtime::critical::with(|cs|SLOT.borrow(cs).borrow_mut().take());drop(p);TICKS.fetch_add(1,SeqCst);}
pub fn run(a:u16,b:u16,_:u16)->u32{
 DROPS.store(0,SeqCst);TICKS.store(0,SeqCst);let p=Arc::new(Probe(a^b));let weak=Arc::downgrade(&p);let Ok(p)=QUEUE.try_wrap(p)else{return 2;};if p.0!=a^b{return 3;}
 #[cfg(target_arch="mc6809")] {
  coco_runtime::critical::with(|cs|*SLOT.borrow(cs).borrow_mut()=Some(p));
  let mut fw=unsafe{coco_runtime::basic::Firmware::claim().unwrap()};let Ok(guard)=(unsafe{fw.vsync(tick)})else{return 4;};
  let mut spins=0u32;while TICKS.load(Acquire)==0&&spins<65536{spins+=1;}drop(guard);if TICKS.load(Acquire)==0{return 5;}
 }
 #[cfg(not(target_arch="mc6809"))]{drop(p);TICKS.store(1,SeqCst);}
 if DROPS.load(Acquire)!=0||weak.upgrade().is_none(){return 6;}
 if unsafe{QUEUE.drain(2)}!=1||DROPS.load(Acquire)!=1||weak.upgrade().is_some(){return 7;}drop(weak);
 #[cfg(target_arch="mc6809")]if unsafe{HEAP.used_bytes()}!=0{return 8;}1
}
