extern crate alloc;
extern crate coco_runtime;
use alloc::vec::Vec;
#[cfg(target_arch="mc6809")]
#[global_allocator]
static HEAP:coco_runtime::arena::GlobalArena<512,32>=unsafe{coco_runtime::arena::GlobalArena::new()};
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let mut sum=0u32;
 for round in 0..32 {
  let mut values=Vec::<u16>::new();if values.try_reserve_exact(8).is_err(){return 1;}
  for i in 0..8 {values.spare_capacity_mut()[i].write(a.wrapping_add((round*8+i) as u16));}
  unsafe{values.set_len(8);}
  for i in 0..8 {sum=sum.wrapping_add((values[i]^b) as u32);}
  // The vector drops every round: a leak exhausts the 512-byte heap.
 }
 // Exactly 32 leaked 16-byte allocations would fill (but not yet exceed)
 // the heap. A 33rd request makes reclamation observable without changing sum.
 let mut reclaimed=Vec::<u16>::new();if reclaimed.try_reserve_exact(8).is_err(){return 2;}
 let mut oversized=Vec::<u8>::new();if oversized.try_reserve_exact(4096).is_ok(){
  #[cfg(target_arch="mc6809")]return 3;
 }
 sum^c as u32
}
