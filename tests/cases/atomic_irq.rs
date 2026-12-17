use coco_runtime::atomic::{AtomicU16,AtomicU32,AtomicBool,Ordering::*};
static COUNT:AtomicU32=AtomicU32::new(0);static TICKS:AtomicU16=AtomicU16::new(0);static PATTERN:AtomicU32=AtomicU32::new(0xffff);static BAD:AtomicBool=AtomicBool::new(false);
unsafe extern "C" fn tick(){let p=PATTERN.load(Acquire);if (p>>16)as u16^p as u16!=0xffff{BAD.store(true,SeqCst);}COUNT.fetch_add(1,SeqCst);TICKS.fetch_add(1,SeqCst);}
pub fn run(a:u16,b:u16,_:u16)->u32{
 COUNT.store(0,SeqCst);TICKS.store(0,SeqCst);BAD.store(false,SeqCst);PATTERN.store(0xffff,SeqCst);
 #[cfg(target_arch="mc6809")]let(mut fw,original)=(unsafe{coco_runtime::basic::Firmware::claim().unwrap()},coco_runtime::critical::masks());
 #[cfg(target_arch="mc6809")]let guard=match unsafe{fw.vsync(tick)}{Ok(g)=>g,Err(_)=>return 2};
 let mut main=0u32;
 while TICKS.load(Acquire)<3&&main<65536{
  let n=a.wrapping_add(main as u16)^b;PATTERN.store(((n as u32)<<16)|(!n as u32&65535),Release);COUNT.fetch_add(1,SeqCst);main+=1;
  #[cfg(not(target_arch="mc6809"))]if main%17==0{unsafe{tick()};}
 }
 #[cfg(target_arch="mc6809")] {drop(guard);if coco_runtime::critical::masks()!=original{return 3;}}
 let ticks=TICKS.load(Acquire);if ticks<3||BAD.load(Relaxed)||COUNT.load(SeqCst)!=main+ticks as u32{return 4;}1
}
