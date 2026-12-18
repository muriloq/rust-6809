extern crate coco_runtime;
#[cfg(target_arch="mc6809")]use coco_runtime::{critical::{self,Mutex},basic::{Firmware,Error}};
#[cfg(target_arch="mc6809")]use core::cell::Cell;
#[cfg(target_arch="mc6809")]static TICKS:Mutex<Cell<u16>>=Mutex::new(Cell::new(0));
#[cfg(target_arch="mc6809")]unsafe extern "C" fn tick(){critical::with(|cs|{let t=TICKS.borrow(cs);t.set(t.get().wrapping_add(1));});}
#[inline(never)]fn mix(x:u32,y:u16)->u32{x.wrapping_add(y as u32).rotate_left(5)^0xa55a6809}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 #[cfg(target_arch="mc6809")]let (mut fw,initial,vector,ctrl)={use core::ptr::read_volatile as r;
  (unsafe{Firmware::claim().unwrap()},critical::masks(),unsafe{[r(0x10d as*const u8),r(0x10e as*const u8)]},unsafe{r(0xff03 as*const u8)&1})};
 #[cfg(target_arch="mc6809")] {
  if !critical::with(|_|matches!(unsafe{fw.vsync(tick)},Err(Error::Busy))){return 0xbad30001;}
 }
 #[cfg(target_arch="mc6809")]let guard=match unsafe{fw.vsync(tick)}{Ok(g)=>g,Err(e)=>return 0xba330000|match e{Error::Busy=>1,Error::NotInitialized=>2,Error::OutOfRange=>3,Error::UnsupportedSource=>4,Error::FloatDivisionByZero=>5,Error::FloatDomain=>6,Error::FloatOutOfRange=>7}};
 #[cfg(target_arch="mc6809")]if !matches!(unsafe{fw.vsync(tick)},Err(Error::Busy)){return 0xbad30002;}
 let mut x=((a as u32)<<16)|b as u32;
 for i in 0..(2048+(c&31)){x=mix(x,i^b);}
 #[cfg(target_arch="mc6809")] {
  let delayed=critical::with(|cs|{let before=TICKS.borrow(cs).get();
   for _ in 0..2048{unsafe{core::ptr::read_volatile(0xff03 as*const u8);}}
   before==TICKS.borrow(cs).get()&&critical::masks()==0x50
  });
  if !delayed{return 0xbad30003;}
  drop(guard);
  use core::ptr::read_volatile as r;
  if critical::masks()!=initial||unsafe{[r(0x10d as*const u8),r(0x10e as*const u8)]}!=vector||unsafe{r(0xff03 as*const u8)&1}!=ctrl{return 0xbad30004;}
  if critical::with(|cs|TICKS.borrow(cs).get())==0{return 0xbad30005;}
 }
 x
}
