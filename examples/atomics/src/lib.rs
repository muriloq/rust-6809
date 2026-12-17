#![no_std]
#![feature(alloc_error_handler)]
use coco_runtime::{atomic::{AtomicU16,Ordering},sync::{Arc,DeferredDrops}};
coco_runtime::application_runtime!(512,32);
static COUNT:AtomicU16=AtomicU16::new(0);
static RELEASES:DeferredDrops<2>=DeferredDrops::new();
struct Probe;impl Drop for Probe{fn drop(&mut self){COUNT.fetch_add(1,Ordering::SeqCst);}}
#[unsafe(no_mangle)]pub extern "C" fn coco_main()->u16{
 #[cfg(target_os="os9")]let mut signals=match unsafe{coco_runtime::os9_signals::Signals::install()}{Ok(s)=>s,Err(_)=>return 6};
 #[cfg(target_os="os9")] {
  let pid=coco_runtime::os9::process_id()as u8;
  if coco_runtime::os9_signals::send(pid,128).is_err(){return 7;}
  coco_runtime::os9::sleep_ticks(1);let mut seen=false;
  if signals.dispatch(1,|code|seen=code==128)!=Ok(1)||!seen{return 8;}
 }

 let Ok(handle)=RELEASES.try_wrap(Arc::new(Probe))else{return 1;};
 let Some(other)=handle.try_clone()else{return 2;};drop(handle);drop(other);
 if COUNT.load(Ordering::Acquire)!=0{return 3;}
 if unsafe{RELEASES.drain(2)}!=2||COUNT.load(Ordering::Acquire)!=1{return 4;}
 if coco_runtime::io::Write::write_all(&mut coco_runtime::io::stdout(),b"COCO ATOMICS OK\r").is_err(){return 5;}
 0
}
