extern crate alloc;
use coco_runtime::collections::{Vec,String};
#[cfg(target_arch="mc6809")]
#[global_allocator]
static HEAP:coco_runtime::arena::GlobalArena<1024,64>=unsafe{coco_runtime::arena::GlobalArena::new()};
pub fn run(a:u16,b:u16,_:u16)->u32{
 for round in 0..12 {
  let mut v=Vec::new();for i in 0..16{v.push(a.wrapping_add(i)^b);}
  let mut text=String::from("CoCo");text.push(':');text.push('é');text.push_str(" Rust");
  if text.len()!=12||text.pop()!=Some('t'){return 2;}
  for expected in ['s','u','R',' ','é',':','o','C','o','C'] {if text.pop()!=Some(expected){return 3;}}
  if !text.is_empty(){return 3;}
  for i in 0..16{if v.pop()!=Some(a.wrapping_add(15-i)^b){return 4;}}
  if !v.is_empty()||round>11{return 5;}
 }
 1
}
