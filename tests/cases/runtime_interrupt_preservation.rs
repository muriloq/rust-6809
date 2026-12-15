extern crate coco_runtime;
#[cfg(target_arch="mc6809")]unsafe extern "C"{fn coco_interrupt_probe()->u16;fn coco_interrupt_clobber();}
pub fn run(a:u16,b:u16,c:u16)->u32{
 #[cfg(target_arch="mc6809")] {
  use coco_runtime::{basic::Firmware,critical};
  let mut fw=unsafe{Firmware::claim().unwrap()};let masks=critical::masks();
  let guard=if c&1==0{unsafe{fw.vsync(coco_interrupt_clobber)}}else{unsafe{fw.cartridge_firq(coco_interrupt_clobber)}};
  let guard=match guard{Ok(g)=>g,Err(_)=>return 0xbad40001};
  if unsafe{coco_interrupt_probe()}!=0{return 0xbad40002;}
  drop(guard);if critical::masks()!=masks{return 0xbad40003;}
 }
 (a as u32)<<16|(b^c)as u32
}
