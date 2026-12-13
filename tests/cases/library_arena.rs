extern crate coco_runtime;
use coco_runtime::arena::Arena;
use core::{alloc::Layout,ptr::NonNull};
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let mut arena=Arena::<256,16>::new();let size=1+(c as usize%16);
 let layout=Layout::from_size_align(size,1).unwrap();let mut ptrs=[NonNull::<u8>::dangling();16];
 for i in 0..16 {ptrs[i]=arena.allocate(layout).unwrap();for j in 0..size {unsafe{ptrs[i].as_ptr().add(j).write((a as u8).wrapping_add(i as u8)^(j as u8));}}}
 if arena.allocate(layout).is_some(){return 1;}
 for i in 0..16 {for j in 0..size {if unsafe{ptrs[i].as_ptr().add(j).read()}!=((a as u8).wrapping_add(i as u8)^(j as u8)){return 2;}}}
 for i in (0..16).step_by(2) {unsafe{arena.deallocate(ptrs[i]);}}
 for i in 0..8 {let p=arena.allocate(layout).unwrap();if p!=ptrs[i*2]{return 3;}for j in 0..size{unsafe{p.as_ptr().add(j).write(b as u8);}}}
 for i in (1..16).step_by(2) {for j in 0..size {if unsafe{ptrs[i].as_ptr().add(j).read()}!=((a as u8).wrapping_add(i as u8)^(j as u8)){return 4;}}}
 0x6809
}
