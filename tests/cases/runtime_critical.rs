extern crate coco_runtime;
#[cfg(target_arch="mc6809")]unsafe extern "C"{fn coco_mask_probe()->u16;fn coco_source_probe()->u16;}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 #[cfg(target_arch="mc6809")] {
  use coco_runtime::critical::{self,Mutex};use core::cell::Cell;
  if unsafe{coco_mask_probe()}!=0{return 0xbad10002;}
  if unsafe{coco_source_probe()}!=0{return 0xbad10003;}
  let initial=critical::masks();let cell=Mutex::new(Cell::new(a));
  let value=critical::with(|cs|{
   if critical::masks()!=0x50{return None;}
   cell.borrow(cs).set(a.wrapping_add(b));
   let inner=critical::with(|nested|{cell.borrow(nested).set(cell.borrow(nested).get()^c);critical::masks()});
   if inner!=0x50||critical::masks()!=0x50{return None;}
   Some(cell.borrow(cs).get())
  });
  if value!=Some(a.wrapping_add(b)^c)||critical::masks()!=initial{return 0xbad10001;}
 }
 ((a.wrapping_add(b)^c)as u32)<<16|a.wrapping_sub(c)as u32
}
