extern crate alloc;
use alloc::{rc::Rc,vec::Vec};
use core::cell::RefCell;
#[cfg(target_arch="mc6809")]
#[global_allocator]
static HEAP:coco_runtime::arena::GlobalArena<1024,64>=unsafe{coco_runtime::arena::GlobalArena::new()};
#[repr(align(16))]struct Frame([u16;144]);
#[repr(C)]struct Pair{left:u16,right:u16}
#[inline(never)]fn update(a:u16,b:u16)->Pair{Pair{left:b,right:a.wrapping_add(b)}}
#[inline(never)]fn reverse(a:u16,b:u16)->Pair{Pair{left:a^b,right:a.wrapping_sub(b)}}
#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
 let mut frame=Frame([0;144]);unsafe{core::ptr::write_volatile(frame.0.as_mut_ptr(),a);}
 let shared=Rc::new(RefCell::new((a,b)));let owner=shared.clone();
 let mut values=Vec::new();if values.try_reserve_exact(8).is_err(){return 0xbad10001;}
 for i in 0..8u16{values.push(a.wrapping_add(i)^b);}
 for i in 0..(c&7){
  let f:fn(u16,u16)->Pair=if i&1==0{update}else{reverse};
  let f=unsafe{core::ptr::read_volatile(&f)};
  let mut pair=owner.borrow_mut();let p=f(pair.0,values[(i&7)as usize]);
  (pair.0,pair.1)=(p.left,p.right);
  values[(i&7)as usize]=p.right;
 }
 let pair=shared.borrow();let mut sum=((pair.0 as u32)<<16)|pair.1 as u32;
 for value in values{sum=sum.wrapping_add(value as u32);}
 let witness=unsafe{core::ptr::read_volatile(frame.0.as_ptr())};
 if witness!=a||Rc::strong_count(&shared)!=2{return 0xbad10002;}
 sum^c as u32
}
pub fn run(a:u16,b:u16,c:u16)->u32{let result=exercise(a,b,c);
 #[cfg(target_arch="mc6809")]if unsafe{HEAP.used_bytes()}!=0{return 0xbad10003;}
 result
}
