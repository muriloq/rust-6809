extern crate alloc;
extern crate coco_runtime;
use alloc::boxed::Box;
#[cfg(target_arch="mc6809")]
#[global_allocator]
static HEAP:coco_runtime::arena::GlobalArena<512,32>=unsafe{coco_runtime::arena::GlobalArena::new()};
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let mut sum=0u32;
 for round in 0..32u16 {
  let mut values=match Box::try_new([0u16;16]){Ok(v)=>v,Err(_)=>return 1};
  for i in 0..16 {values[i]=a.wrapping_add(round.wrapping_mul(16)).wrapping_add(i as u16)^b;}
  for i in 0..16 {sum=sum.wrapping_add(values[i] as u32);}
 }
 sum^c as u32
}
