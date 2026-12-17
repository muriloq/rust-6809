#[cfg(target_arch="mc6809")]#[global_allocator]static HEAP:coco_runtime::arena::GlobalArena<512,32>=unsafe{coco_runtime::arena::GlobalArena::new()};
#[cfg(target_os="os9")]use coco_runtime::{sync::Arc,atomic::{AtomicU16,Ordering::*}};
#[cfg(target_os="os9")]static DROPS:AtomicU16=AtomicU16::new(0);
#[cfg(target_os="os9")]struct Probe(u16);
#[cfg(target_os="os9")]impl Drop for Probe{fn drop(&mut self){DROPS.fetch_add(1,SeqCst);}}
pub fn run(a:u16,b:u16,_:u16)->u32{
 #[cfg(target_os="os9")]{
 use coco_runtime::os9_signals::{Signals,Error,send};
 let Ok(mut signals)=(unsafe{Signals::install()})else{return 2;};
 #[cfg(target_arch="mc6809")]if (&HEAP as *const _ as usize)%core::mem::align_of_val(&HEAP)!=0{return 9;}
 DROPS.store(0,SeqCst);
 let p=Arc::new(Probe(a^b));let weak=Arc::downgrade(&p);let mut callback_owner=Some(p.clone());drop(p);
 let pid=coco_runtime::os9::process_id()as u8;let mut error=0;
 signals.with_exclusion(|s|{
  if send(pid,129).is_err(){error=3;return;}coco_runtime::os9::sleep_ticks(1);
  if s.dispatch(1,|_|{drop(callback_owner.take());})!=Err(Error::SectionActive)||DROPS.load(Acquire)!=0{error=4;}
 });
 if error!=0{return error;}if callback_owner.as_ref().map(|p|p.0)!=Some(a^b){return 5;}
 if signals.dispatch(1,|code|{if code!=129{error=6;}drop(callback_owner.take());})!=Ok(1)||error!=0{return 6;}
 if DROPS.load(Acquire)!=1||weak.upgrade().is_some(){return 7;}drop(weak);
 #[cfg(target_arch="mc6809")]if unsafe{HEAP.used_bytes()}!=0{return 8;}
 }
 #[cfg(not(target_os="os9"))]let _=(a,b);
 1
}
